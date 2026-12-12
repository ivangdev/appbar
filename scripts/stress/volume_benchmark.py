"""Benchmark de volumen: siembra ordenes sinteticas en la BD de estres y
mide las consultas reales de la app con EXPLAIN (ANALYZE, BUFFERS).

Requiere la BD aislada creada y migrada (blb_stress). Nunca apunta a `blb`:
verifica que POSTGRES_DB contenga 'stress'/'test' antes de escribir.

Uso:
    POSTGRES_DB=blb_stress backend/.venv/bin/python scripts/stress/volume_benchmark.py --targets 10000,100000,1000000
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

import psycopg
from app.core.config import settings


def _ensure_seed(conn: psycopg.Connection) -> tuple[str, list[str], list[str]]:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM users WHERE email='volumen@blb.com'")
        row = cur.fetchone()
        if row:
            user_id = str(row[0])
        else:
            cur.execute(
                "INSERT INTO users(name,email,password_hash,role) VALUES ('Volumen','volumen@blb.com','x','waiter') RETURNING id"
            )
            user_id = str(cur.fetchone()[0])
        cur.execute(
            "INSERT INTO categories(name) VALUES ('Volumen') ON CONFLICT DO NOTHING"
        )
        cur.execute("SELECT id FROM categories WHERE name='Volumen'")
        cat_id = cur.fetchone()[0]
        products: list[str] = []
        for i in range(3):
            cur.execute(
                "INSERT INTO products(name,category_id,price,cost) VALUES (%s,%s,5000,3000) RETURNING id",
                (f"VolEstres{i}", cat_id),
            )
            products.append(str(cur.fetchone()[0]))
        cur.execute("SELECT count(*) FROM tables WHERE label='vol'")
        n_tables = cur.fetchone()[0]
        if n_tables < 500:
            cur.execute(
                """
                INSERT INTO tables(table_number,label,status,is_active)
                SELECT 1 + floor(random()*999)::int, 'vol', 'free', false
                FROM generate_series(1, %s)
                """,
                (500 - n_tables,),
            )
        cur.execute("SELECT id::text FROM tables WHERE label='vol'")
        tables = [r[0] for r in cur.fetchall()]
    conn.commit()
    return user_id, products, tables


def _insert_batch(
    conn: psycopg.Connection,
    user_id: str,
    products: list[str],
    tables: list[str],
    qty: int,
) -> float:
    start = time.perf_counter()
    with conn.cursor() as cur:
        cur.execute(
            "CREATE TEMP TABLE vol_ids(id uuid, paid_at timestamptz) ON COMMIT DROP"
        )
        cur.execute(
            """
            WITH base AS (
                SELECT *,
                       (now() - random() * interval '180 days') AS ts
                FROM generate_series(1, %s) g
            ),
            ins AS (
                INSERT INTO orders(table_id,user_id,status,subtotal,total_amount,amount_paid,paid_at,created_at,updated_at)
                SELECT (%s::uuid[]) [1 + floor(random() * %s)::int],
                       %s::uuid, 'paid', 15000, 15000, 15000,
                       ts + interval '5 minutes', ts, ts
                FROM base
                RETURNING id, paid_at
            )
            INSERT INTO vol_ids SELECT id, paid_at FROM ins
            """,
            (qty, tables, len(tables), user_id),
        )
        cur.execute(
            """
            INSERT INTO order_items(order_id,product_id,quantity,paid_quantity,unit_price,total_price)
            SELECT v.id, (%s::uuid[]) [1 + (n %% 3)], 1, 1, 5000, 5000
            FROM vol_ids v, generate_series(1,3) n
            """,
            (products,),
        )
        cur.execute(
            """
            INSERT INTO payments(order_id,amount,method,payment_date,user_id)
            SELECT v.id, 15000, 'cash', v.paid_at, %s::uuid FROM vol_ids v
            """,
            (user_id,),
        )
        cur.execute(
            """
            INSERT INTO payment_allocations(payment_id,order_item_id,quantity,amount)
            SELECT p.id, i.id, 1, 5000
            FROM payments p
            JOIN vol_ids v ON v.id = p.order_id
            JOIN order_items i ON i.order_id = p.order_id
            """
        )
    conn.commit()
    return time.perf_counter() - start


def _explain(
    conn: psycopg.Connection, label: str, sql: str, params: tuple = ()
) -> dict:
    with conn.cursor() as cur:
        cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {sql}", params)
        plan = "\n".join(r[0] for r in cur.fetchall())
    match = re.search(r"Execution Time: ([\d.]+) ms", plan)
    exec_ms = float(match.group(1)) if match else -1
    first_lines = "\n".join(plan.splitlines()[:4])
    print(f"  {label:<28} {exec_ms:>9.2f} ms")
    return {"label": label, "execution_ms": exec_ms, "plan_head": first_lines}


def _measure(conn: psycopg.Connection, user_id: str) -> dict:
    print("  Consultas reales (EXPLAIN ANALYZE):")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id::text, table_id::text FROM orders WHERE user_id=%s ORDER BY paid_at DESC LIMIT 1",
            (user_id,),
        )
        sample_order, sample_table = cur.fetchone()
        cur.execute(
            "SELECT date_trunc('day', max(paid_at))::date FROM orders WHERE user_id=%s",
            (user_id,),
        )
        busy_day = cur.fetchone()[0]
        cur.execute(
            "SELECT count(*) FROM orders WHERE user_id=%s AND paid_at >= %s AND paid_at < %s + interval '1 day'",
            (user_id, busy_day, busy_day),
        )
        busy_count = cur.fetchone()[0]
    results = [
        _explain(
            conn,
            "orden activa por mesa",
            "SELECT * FROM orders WHERE table_id=%s AND status IN ('open','closed','partially_paid')",
            (sample_table,),
        ),
        _explain(
            conn,
            "items de una orden",
            "SELECT * FROM order_items WHERE order_id=%s",
            (sample_order,),
        ),
        _explain(
            conn,
            "reporte diario by_table (1 dia)",
            """
            SELECT t.table_number, sum(o.total_amount) FROM orders o
            JOIN tables t ON t.id=o.table_id
            WHERE o.status='paid' AND o.paid_at >= %s AND o.paid_at < %s + interval '1 day'
            GROUP BY t.table_number ORDER BY 1
            """,
            (busy_day, busy_day),
        ),
        _explain(
            conn,
            "reporte diario by_product (1 dia)",
            """
            SELECT p.name, sum(i.quantity), sum(i.total_price) FROM order_items i
            JOIN orders o ON o.id=i.order_id JOIN products p ON p.id=i.product_id
            WHERE o.status='paid' AND o.paid_at >= %s AND o.paid_at < %s + interval '1 day'
            GROUP BY p.name
            """,
            (busy_day, busy_day),
        ),
        _explain(
            conn,
            "historial del dia (sin limite)",
            "SELECT * FROM orders WHERE created_at >= %s AND created_at < %s + interval '1 day' ORDER BY created_at DESC",
            (busy_day, busy_day),
        ),
        _explain(
            conn,
            "analitica 30 dias por dia",
            """
            SELECT date_trunc('day', paid_at) AS d, count(*), sum(total_amount) FROM orders
            WHERE status='paid' AND paid_at >= %s - interval '30 days' AND paid_at < %s + interval '1 day'
            GROUP BY d ORDER BY d
            """,
            (busy_day, busy_day),
        ),
    ]
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
            FROM pg_stat_user_tables
            WHERE relname IN ('orders','order_items','payments','payment_allocations')
            ORDER BY pg_total_relation_size(relid) DESC
            """
        )
        sizes = {r[0]: r[1] for r in cur.fetchall()}
        cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
        db_size = cur.fetchone()[0]
    print(f"  dia ocupado de muestra: {busy_day} ({busy_count} ordenes ese dia)")
    print(f"  tamano BD={db_size} tablas={sizes}")
    return {
        "queries": results,
        "busy_day": str(busy_day),
        "busy_count": busy_count,
        "db_size": db_size,
        "sizes": sizes,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--targets", default="10000,100000,1000000")
    args = parser.parse_args()
    targets = [int(v) for v in args.targets.split(",") if v.strip()]

    db_name = settings.POSTGRES_DB
    if "stress" not in db_name and "test" not in db_name:
        print(
            f"ABORTADO: POSTGRES_DB={db_name!r} no es una BD de estres/test",
            file=sys.stderr,
        )
        return 2

    print(f"BD destino: {db_name} (aislada)")
    # psycopg no acepta el dialecto de SQLAlchemy en la URL.
    conninfo = settings.database_url.replace(
        "postgresql+psycopg://", "postgresql://", 1
    )
    with psycopg.connect(conninfo) as conn:
        user_id, products, tables = _ensure_seed(conn)
        for target in targets:
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM orders WHERE user_id=%s", (user_id,))
                current = cur.fetchone()[0]
            remaining = target - current
            if remaining > 0:
                batches = 0
                start = time.perf_counter()
                while remaining > 0:
                    qty = min(50_000, remaining)
                    elapsed = _insert_batch(conn, user_id, products, tables, qty)
                    print(f"  lote {qty}: {elapsed:.1f}s")
                    remaining -= qty
                    batches += 1
                print(
                    f"== {target} ordenes (sembradas en {time.perf_counter() - start:.1f}s) =="
                )
            else:
                print(f"== {target} ordenes (ya existian {current}) ==")
            _measure(conn, user_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
