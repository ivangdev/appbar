"""Harness de estres local contra una instancia aislada del backend.

Uso (con el backend de estres en :8001 y credenciales semilla en infra/.env):
    backend/.venv/bin/python scripts/stress/stress_harness.py --base http://127.0.0.1:8001 --vus 5,25,50,100 --seconds 20

Flujo por usuario virtual: login, crear mesa, abrir orden, agregar 3 cervezas
de marcas distintas, subir/bajar cantidad (y verificar que el item NO salte de
lugar), pago parcial por items, pago total, lecturas de catalogo/reportes.
Valida invariantes en cada respuesta: orden estable de items, sin sobrepago,
paid_quantity <= quantity.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import sys
import time
import uuid
from collections import defaultdict
from pathlib import Path

import httpx

REPO = Path(__file__).resolve().parents[2]


def _seed_credentials() -> tuple[str, str]:
    """Lee el admin semilla desde infra/.env (sin imprimirlo)."""
    try:
        from dotenv import dotenv_values

        values = dotenv_values(REPO / "infra" / ".env")
        email = values.get("INITIAL_ADMIN_EMAIL") or "admin@boliranalosbros.com"
        password = values.get("INITIAL_ADMIN_PASSWORD") or "admin12345"
        return str(email), str(password)
    except Exception:  # noqa: BLE001 - fallback a defaults de seed
        return "admin@boliranalosbros.com", "admin12345"


class Metrics:
    def __init__(self) -> None:
        self.latencies: dict[str, list[float]] = defaultdict(list)
        self.errors: dict[str, int] = defaultdict(int)
        self.invariant_violations: list[str] = []
        self.completed_orders = 0

    def record(self, label: str, elapsed: float, status: int) -> None:
        self.latencies[label].append(elapsed)
        if status >= 400:
            self.errors[f"{label}:{status}"] += 1

    def summary(self) -> dict:
        out: dict = {}
        for label, values in sorted(self.latencies.items()):
            if not values:
                continue
            values.sort()
            n = len(values)
            out[label] = {
                "count": n,
                "p50_ms": round(statistics.median(values) * 1000, 1),
                "p95_ms": round(values[int(n * 0.95) - 1] * 1000, 1)
                if n >= 20
                else round(values[-1] * 1000, 1),
                "p99_ms": round(values[int(n * 0.99) - 1] * 1000, 1)
                if n >= 100
                else round(values[-1] * 1000, 1),
                "max_ms": round(values[-1] * 1000, 1),
            }
        return {
            "endpoints": out,
            "errors": dict(sorted(self.errors.items())),
            "invariant_violations": self.invariant_violations[:20],
            "invariant_violation_count": len(self.invariant_violations),
            "completed_orders": self.completed_orders,
        }


async def _timed(
    client: httpx.AsyncClient,
    metrics: Metrics,
    label: str,
    method: str,
    path: str,
    **kw,
):
    start = time.perf_counter()
    try:
        resp = await client.request(method, path, **kw)
        metrics.record(label, time.perf_counter() - start, resp.status_code)
        return resp
    except httpx.TimeoutException:
        metrics.record(label, time.perf_counter() - start, 999)
        metrics.errors[f"{label}:timeout"] += 1
        raise


async def _setup(client: httpx.AsyncClient, base: str, n_users: int) -> dict:
    email, password = _seed_credentials()
    resp = await client.post(
        f"{base}/v1/auth/token", json={"email": email, "password": password}
    )
    resp.raise_for_status()
    suffix = uuid.uuid4().hex[:8]
    cat = await client.post("/v1/categories", json={"name": f"Estres {suffix}"})
    cat.raise_for_status()
    products = []
    for i in range(3):
        prod = await client.post(
            "/v1/products",
            json={
                "name": f"CervezaEstres{i} {suffix}",
                "category_id": cat.json()["id"],
                "price": 5000,
                "cost": 3000,
            },
        )
        prod.raise_for_status()
        products.append(prod.json()["id"])
    waiters = []
    for i in range(n_users):
        w = await client.post(
            "/v1/users",
            json={
                "name": f"Estres {i}",
                "email": f"estres-{suffix}-{i}@blb.com",
                "password": "secret12345",
                "role": "waiter",
            },
        )
        w.raise_for_status()
        waiters.append((w.json()["email"], "secret12345"))
    # Login de admin no debe quedar en este cliente compartido.
    client.cookies.clear()
    return {"products": products, "waiters": waiters}


async def _vu(
    vu_id: int,
    base: str,
    email: str,
    password: str,
    products: list[str],
    deadline: float,
    metrics: Metrics,
    rng: random.Random,
) -> None:
    timeout = httpx.Timeout(35.0, connect=10.0)
    async with httpx.AsyncClient(base_url=base, timeout=timeout) as client:
        # Login escalonado: una tormenta de Argon2 simultanea satura el pool
        # antes de medir el flujo; el escalonado simula llegadas reales.
        await asyncio.sleep(rng.uniform(0, 1.0))
        try:
            resp = await _timed(
                client,
                metrics,
                "login",
                "POST",
                "/v1/auth/token",
                json={"email": email, "password": password},
            )
        except httpx.TimeoutException:
            return
        if resp.status_code != 200:
            return
        iteration = 0
        while time.perf_counter() < deadline:
            iteration += 1
            try:
                await _one_order(client, products, metrics, rng, vu_id + 1)
            except httpx.TimeoutException:
                continue
            except httpx.HTTPStatusError:
                continue
            except Exception as exc:  # noqa: BLE001 - contar y seguir
                metrics.errors[f"vu_exception:{type(exc).__name__}"] += 1


async def _one_order(
    client: httpx.AsyncClient,
    products: list[str],
    metrics: Metrics,
    rng: random.Random,
    table_number: int,
) -> None:
    # table_number valido: 1..999 unico entre activas; cada VU reusa el suyo
    # (la mesa se archiva al pagar, liberando el numero para la siguiente orden).
    resp = await _timed(
        client,
        metrics,
        "create_table",
        "POST",
        "/v1/tables",
        json={"table_number": table_number},
    )
    if resp.status_code != 201:
        return
    table_id = resp.json()["id"]
    resp = await _timed(
        client, metrics, "open_order", "POST", "/v1/orders", json={"table_id": table_id}
    )
    if resp.status_code != 201:
        return
    order_id = resp.json()["id"]
    item_ids = []
    for pid in products:
        resp = await _timed(
            client,
            metrics,
            "add_item",
            "POST",
            f"/v1/orders/{order_id}/items",
            json={"product_id": pid, "quantity": 1},
        )
        if resp.status_code != 201:
            return
        item_ids.append(resp.json()["id"])
    resp = await _timed(
        client, metrics, "get_order", "GET", f"/v1/orders?table_id={table_id}"
    )
    before = [i["id"] for i in resp.json()["items"]]
    resp = await _timed(
        client,
        metrics,
        "patch_qty",
        "PATCH",
        f"/v1/orders/items/{item_ids[1]}",
        json={"quantity": 2},
    )
    if resp.status_code != 200:
        return
    resp = await _timed(
        client, metrics, "get_order", "GET", f"/v1/orders?table_id={table_id}"
    )
    after = [i["id"] for i in resp.json()["items"]]
    if after != before:
        metrics.invariant_violations.append(
            f"orden de items salto: {before} -> {after}"
        )
    for item in resp.json()["items"]:
        if item["paid_quantity"] > item["quantity"]:
            metrics.invariant_violations.append("paid_quantity > quantity")
    resp = await _timed(
        client,
        metrics,
        "patch_qty",
        "PATCH",
        f"/v1/orders/items/{item_ids[1]}",
        json={"quantity": 1},
    )
    if resp.status_code != 200:
        return
    # Pago parcial del primer item.
    resp = await _timed(
        client,
        metrics,
        "pay_partial",
        "POST",
        f"/v1/orders/{order_id}/pay",
        json={
            "amount": 5000,
            "method": "cash",
            "allocations": [{"item_id": item_ids[0], "quantity": 1}],
        },
    )
    if resp.status_code != 200:
        metrics.invariant_violations.append(f"pay_partial status={resp.status_code}")
        return
    remaining = resp.json()["remaining"]
    if (
        resp.json()["order"]["amount_paid"] + remaining
        != resp.json()["order"]["total_amount"]
    ):
        metrics.invariant_violations.append("amount_paid + remaining != total")
    # Lecturas de catalogo/reportes intercaladas.
    if rng.random() < 0.5:
        await _timed(client, metrics, "list_products", "GET", "/v1/products")
    if rng.random() < 0.2:
        await _timed(client, metrics, "daily_report", "GET", "/v1/reports/daily")
    # Pago del saldo.
    resp = await _timed(
        client,
        metrics,
        "pay_total",
        "POST",
        f"/v1/orders/{order_id}/pay",
        json={"amount": remaining, "method": "nequi"},
    )
    if resp.status_code != 200:
        metrics.invariant_violations.append(f"pay_total status={resp.status_code}")
        return
    if resp.json()["order"]["status"] != "paid" or resp.json()["remaining"] != 0:
        metrics.invariant_violations.append(
            "tras pago total la orden no quedo paid/saldo 0"
        )
    metrics.completed_orders += 1


async def _run_stage(base: str, setup: dict, vus: int, seconds: float) -> dict:
    print(f"\n=== Etapa: {vus} VUs x {seconds}s ===", flush=True)
    metrics = Metrics()
    deadline = time.perf_counter() + seconds
    waiters = setup["waiters"]
    tasks = [
        asyncio.create_task(
            _vu(
                i,
                base,
                *waiters[i % len(waiters)],
                setup["products"],
                deadline,
                metrics,
                random.Random(i * 7919 + vus),
            )
        )
        for i in range(vus)
    ]
    await asyncio.gather(*tasks, return_exceptions=True)
    summary = metrics.summary()
    total_req = sum(v["count"] for v in summary["endpoints"].values())
    print(
        f"requests={total_req} ordenes_completas={summary['completed_orders']} "
        f"errores={summary['errors']} invariantes_rotas={summary['invariant_violation_count']}"
    )
    for label, s in summary["endpoints"].items():
        print(
            f"  {label:<16} n={s['count']:>6} p50={s['p50_ms']:>8}ms p95={s['p95_ms']:>8}ms p99={s['p99_ms']:>8}ms max={s['max_ms']:>8}ms"
        )
    return {"vus": vus, "seconds": seconds, **summary}


async def _main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8001")
    parser.add_argument("--vus", default="5,25,50,100")
    parser.add_argument("--seconds", type=float, default=20)
    parser.add_argument("--out", default="/tmp/opencode/stress-results.json")
    args = parser.parse_args()

    stages = [int(v) for v in args.vus.split(",") if v.strip()]
    max_vus = max(stages)
    timeout = httpx.Timeout(35.0, connect=10.0)
    async with httpx.AsyncClient(base_url=args.base, timeout=timeout) as client:
        setup = await _setup(client, args.base, max_vus)
    print(f"setup: {len(setup['waiters'])} meseros, {len(setup['products'])} productos")
    results = []
    for vus in stages:
        results.append(await _run_stage(args.base, setup, vus, args.seconds))
        Path(args.out).write_text(json.dumps(results, indent=2))
    Path(args.out).write_text(json.dumps(results, indent=2))
    print(f"\nResultados en {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
