"""Sondas de seguridad contra la instancia AISLADA de estres (:8001).

Nunca contra la app desplegada: exige POSTGRES_DB con 'stress' cuando toca
la BD directamente (sonda de degradacion de rol) y solo habla con --base.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

import httpx
import websockets

REPO = Path(__file__).resolve().parents[2]
FINDINGS: list[str] = []


def note(label: str, result: str, detail: str = "") -> None:
    FINDINGS.append(f"{label}: {result} {detail}".strip())
    print(f"[{result}] {label} {detail}")


def _admin_creds() -> tuple[str, str]:
    from dotenv import dotenv_values

    values = dotenv_values(REPO / "infra" / ".env")
    return (
        str(values.get("INITIAL_ADMIN_EMAIL") or "admin@boliranalosbros.com"),
        str(values.get("INITIAL_ADMIN_PASSWORD") or "admin12345"),
    )


async def _login(
    client: httpx.AsyncClient, email: str, password: str
) -> httpx.Response:
    resp = await client.post(
        "/v1/auth/token", json={"email": email, "password": password}
    )
    resp.raise_for_status()
    return resp


async def main_async(base: str) -> None:
    suffix = uuid.uuid4().hex[:8]
    admin_email, admin_pw = _admin_creds()
    async with httpx.AsyncClient(base_url=base, timeout=30) as admin:
        resp = await admin.post(
            "/v1/auth/token", json={"email": admin_email, "password": admin_pw}
        )
        cookie = resp.headers.get("set-cookie", "")
        body_has_token = "access_token" in resp.json()
        note(
            "login devuelve JWT en el cuerpo JSON",
            "OBSERVED" if body_has_token else "OK",
            "(ademas de la cookie HttpOnly)" if body_has_token else "",
        )
        flags = [
            f
            for f in ("HttpOnly", "SameSite=lax", "Secure", "Max-Age=86400")
            if f.lower() in cookie.lower()
        ]
        note("flags de cookie de sesion", "OK", f"presentes={flags}")

        waiters = {}
        for tag in ("a", "b"):
            email = f"probe-{tag}-{suffix}@blb.com"
            r = await admin.post(
                "/v1/users",
                json={
                    "name": f"Probe {tag}",
                    "email": email,
                    "password": "secret12345",
                    "role": "waiter",
                },
            )
            r.raise_for_status()
            waiters[tag] = (email, r.json()["id"])

        # 3) Sin autenticacion: todo protegido debe responder 401.
        async with httpx.AsyncClient(base_url=base, timeout=30) as anon:
            for path in (
                "/v1/tables",
                "/v1/products",
                "/v1/categories",
                "/v1/orders/history",
                "/v1/reports/daily",
                "/v1/users",
            ):
                r = await anon.get(path)
                note(
                    f"anonimo GET {path}",
                    "OK" if r.status_code == 401 else "FAIL",
                    f"status={r.status_code}",
                )
            r = await anon.post("/v1/auth/logout")
            note(
                "logout sin sesion",
                "OBSERVED",
                f"status={r.status_code} (no limpia cookie)",
            )

    async with (
        httpx.AsyncClient(base_url=base, timeout=30) as wa,
        httpx.AsyncClient(base_url=base, timeout=30) as wb,
    ):
        await _login(wa, waiters["a"][0], "secret12345")
        await _login(wb, waiters["b"][0], "secret12345")
        # 4) Autorizacion por rol.
        r = await wa.get("/v1/users")
        note(
            "mesero lista usuarios (admin-only)",
            "OK" if r.status_code == 403 else "FAIL",
            f"status={r.status_code}",
        )
        r = await wa.post(
            "/v1/products",
            json={
                "name": f"X {suffix}",
                "category_id": "00000000-0000-0000-0000-000000000000",
                "price": 1,
            },
        )
        # 403 esperado si el endpoint es admin-only; 422/404 indicaria que paso el filtro de rol.
        note(
            "mesero crea producto (admin-only)",
            "OK" if r.status_code == 403 else "OBSERVED",
            f"status={r.status_code}",
        )

        # 5) Operacion entre meseros: otro mesero paga la orden de A (sin ownership).
        async with httpx.AsyncClient(base_url=base, timeout=30) as admin2:
            admin2.cookies.clear()
            er, pw = _admin_creds()
            await admin2.post("/v1/auth/token", json={"email": er, "password": pw})
            cat = (
                await admin2.post("/v1/categories", json={"name": f"ProbeCat {suffix}"})
            ).json()
            prod = (
                await admin2.post(
                    "/v1/products",
                    json={
                        "name": f"ProbeProd {suffix}",
                        "category_id": cat["id"],
                        "price": 5000,
                        "cost": 1,
                    },
                )
            ).json()
        table = (
            await wa.post(
                "/v1/tables", json={"table_number": 900 + (int(suffix[:2], 16) % 90)}
            )
        ).json()
        r = await wb.delete(f"/v1/tables/{table['id']}")
        note(
            "mesero B borra mesa (admin-only)",
            "OK" if r.status_code == 403 else "FAIL",
            f"status={r.status_code}",
        )
        order = (await wa.post("/v1/orders", json={"table_id": table["id"]})).json()
        item = (
            await wa.post(
                f"/v1/orders/{order['id']}/items",
                json={"product_id": prod["id"], "quantity": 1},
            )
        ).json()
        r = await wb.post(
            f"/v1/orders/{order['id']}/pay",
            json={
                "amount": 5000,
                "method": "cash",
                "allocations": [{"item_id": item["id"], "quantity": 1}],
            },
        )
        note(
            "mesero B paga orden de mesero A (sin ownership)",
            "OBSERVED" if r.status_code == 200 else "OK",
            f"status={r.status_code}",
        )

        # 6) Cambiar password no invalida tokens previos.
        token_cookie_b = wb.cookies.get("access_token", "")
        r = await wb.post(
            "/v1/auth/change-password",
            json={"current_password": "secret12345", "new_password": "secret12345X"},
        )
        me_after = await wb.get("/v1/auth/me")
        note(
            "token previo sigue valido tras cambiar password",
            "OBSERVED" if me_after.status_code == 200 else "OK",
            f"change={r.status_code} me_con_token_viejo={me_after.status_code} cookie_len={len(token_cookie_b)}",
        )

        # 10) Inyeccion / fuga de errores.
        r = await wa.get("/v1/orders?table_id=' OR 1=1 --")
        note(
            "inyeccion en table_id",
            "OK" if r.status_code in (401, 422) else "FAIL",
            f"status={r.status_code}",
        )
        leak = any(
            s in r.text for s in ("SELECT", "Traceback", "psycopg", "sqlalchemy")
        )
        note("fuga de SQL/stack en errores", "FAIL" if leak else "OK", "")

    # 7) Degradacion de rol: HTTP fuerza re-login, el WS no.
    await _role_downgrade_probe(base, waiters["a"])

    # 8-9) WS: sin auth y flood de conexiones del mismo usuario.
    await _ws_probes(base, waiters["a"][0])


async def _role_downgrade_probe(base: str, waiter: tuple[str, str]) -> None:
    from app.core.config import settings

    if "stress" not in settings.POSTGRES_DB:
        note("sonda de rol WS", "SKIPPED", "POSTGRES_DB no es de estres")
        return
    import psycopg

    email = waiter[0]
    async with httpx.AsyncClient(base_url=base, timeout=30) as client:
        await _login(client, email, "secret12345")
        cookie = client.cookies.get("access_token", "")
        conninfo = settings.database_url.replace(
            "postgresql+psycopg://", "postgresql://", 1
        )
        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            cur.execute("UPDATE users SET role='admin' WHERE email=%s", (email,))
            conn.commit()
        me = await client.get("/v1/auth/me")
        note(
            "HTTP tras cambio de rol (token waiter, usuario admin)",
            "OK" if me.status_code == 401 else "FAIL",
            f"status={me.status_code}",
        )
        ws_ok = False
        try:
            async with websockets.connect(
                f"{base.replace('http', 'ws')}/ws/tables",
                additional_headers={"Cookie": f"access_token={cookie}"},
            ) as ws:
                ws_ok = True
                await ws.close()
        except Exception:  # noqa: BLE001 - cualquier rechazo cuenta como OK
            ws_ok = False
        note(
            "WS tras cambio de rol",
            "OBSERVED" if ws_ok else "OK",
            "acepta conexion con claim de rol obsoleto" if ws_ok else "rechazada",
        )
        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            cur.execute("UPDATE users SET role='waiter' WHERE email=%s", (email,))
            conn.commit()


async def _ws_probes(base: str, email: str) -> None:
    ws_url = f"{base.replace('http', 'ws')}/ws/tables"
    try:
        async with websockets.connect(ws_url) as ws:
            await ws.close()
        note("WS sin autenticacion", "FAIL", "conexion aceptada")
    except Exception:  # noqa: BLE001
        note("WS sin autenticacion", "OK", "conexion rechazada")

    async with httpx.AsyncClient(base_url=base, timeout=30) as client:
        await _login(client, email, "secret12345")
        cookie = client.cookies.get("access_token", "")
    conns = []
    try:
        for _ in range(30):
            conns.append(
                await websockets.connect(
                    ws_url, additional_headers={"Cookie": f"access_token={cookie}"}
                )
            )
        note(
            "flood WS mismo usuario (30 conexiones)",
            "OBSERVED",
            f"aceptadas={len(conns)} (sin limite por usuario)",
        )
    except Exception as exc:  # noqa: BLE001
        note(
            "flood WS mismo usuario",
            "OK",
            f"rechazada en {len(conns)}: {type(exc).__name__}",
        )
    for ws in conns:
        await ws.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8001")
    args = parser.parse_args()
    asyncio.run(main_async(args.base))
    print("\n--- Resumen ---")
    for line in FINDINGS:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
