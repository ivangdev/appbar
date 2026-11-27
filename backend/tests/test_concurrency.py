"""Test de concurrencia: dos pagos simultáneos sobre la misma orden.

Verifica que el bloqueo de fila (``SELECT ... FOR UPDATE``) en ``pay_order``
serializa las mutaciones de dinero: de dos pagos totales concurrentes, solo
uno debe aplicarse y el otro debe recibir 409 (sin saldo pendiente), sin
sobrepagar la orden ni violar ``paid_quantity <= quantity``.

Usa el ``engine`` real (dos conexiones independientes) y un ``get_db``
thread-local para simular dos clientes concurrentes.
"""

from __future__ import annotations

import random
import threading
import uuid
from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import engine, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.category import Category
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.table import Table
from app.models.user import User


def _free_table_number(db: Session) -> int:
    existing = {t.table_number for t in db.scalars(select(Table)).all()}
    while True:
        candidate = random.randint(100_000, 999_999)
        if candidate not in existing:
            return candidate


def test_concurrent_full_payments_do_not_overpay() -> None:
    # --- Setup con datos persistidos (fuera de la transacción de fixtures) ---
    with Session(engine) as s:
        user = User(
            name="Test Concurrencia",
            email=f"conc-{uuid.uuid4().hex}@posbar.com",
            password_hash=hash_password("secret12345"),
            role="waiter",
        )
        s.add(user)
        s.flush()
        category = Category(name=f"Concurrencia {uuid.uuid4().hex[:8]}")
        s.add(category)
        s.flush()
        product = Product(
            name=f"Poker {uuid.uuid4().hex[:8]}",
            category_id=category.id,
            price=5000,
            cost=2000,
        )
        s.add(product)
        s.flush()
        table = Table(table_number=_free_table_number(s))
        s.add(table)
        s.flush()
        order = Order(table_id=table.id, user_id=user.id, status="open")
        s.add(order)
        s.flush()
        s.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=2,
                unit_price=5000,
                total_price=10000,
            )
        )
        s.commit()
        order_id = str(order.id)
        user_id = str(user.id)
        table_id = str(table.id)
        category_id = str(category.id)
        product_id = str(product.id)

    token = create_access_token(user_id, "waiter")

    # --- get_db thread-local: cada hilo usa su propia sesión/transacción ---
    local = threading.local()

    def override_get_db() -> Iterator[Session]:
        session = Session(engine)
        local.session = session
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    statuses: list[int] = []
    barrier = threading.Barrier(2)

    def pay_full() -> None:
        barrier.wait()
        with TestClient(app) as client:
            response = client.post(
                f"/v1/orders/{order_id}/pay",
                json={"amount": 10000, "method": "cash"},
                cookies={"access_token": token},
            )
            statuses.append(response.status_code)

    threads = [threading.Thread(target=pay_full) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    app.dependency_overrides.clear()

    # --- Verificación: un pago aplicado (200) y el otro rechazado (409) ---
    assert sorted(statuses) == [200, 409], f"status inesperados: {statuses}"

    with Session(engine) as s:
        loaded = s.get(Order, uuid.UUID(order_id))
        assert loaded is not None
        assert loaded.amount_paid == loaded.total_amount == 10000
        assert loaded.status == "paid"
        item = s.scalar(select(OrderItem).where(OrderItem.order_id == loaded.id))
        assert item is not None
        assert item.paid_quantity == item.quantity == 2

    # --- Limpieza (best-effort) ---
    with Session(engine) as s:
        s.execute(OrderItem.__table__.delete().where(OrderItem.order_id == uuid.UUID(order_id)))
        order_obj = s.get(Order, uuid.UUID(order_id))
        if order_obj is not None:
            s.delete(order_obj)
        table_obj = s.get(Table, uuid.UUID(table_id))
        if table_obj is not None:
            s.delete(table_obj)
        product_obj = s.get(Product, uuid.UUID(product_id))
        if product_obj is not None:
            s.delete(product_obj)
        category_obj = s.get(Category, uuid.UUID(category_id))
        if category_obj is not None:
            s.delete(category_obj)
        user_obj = s.get(User, uuid.UUID(user_id))
        if user_obj is not None:
            s.delete(user_obj)
        s.commit()


def test_concurrent_payments_deduct_stock_once() -> None:
    """Dos ordenes distintas compiten por 1 unidad de stock: solo una gana."""
    with Session(engine) as s:
        user = User(
            name="Test Stock Conc",
            email=f"stock-conc-{uuid.uuid4().hex}@posbar.com",
            password_hash=hash_password("secret12345"),
            role="waiter",
        )
        s.add(user)
        s.flush()
        category = Category(name=f"Stock Conc {uuid.uuid4().hex[:8]}")
        s.add(category)
        s.flush()
        product = Product(
            name=f"Unitario {uuid.uuid4().hex[:8]}",
            category_id=category.id,
            price=5000,
            cost=2000,
            stock=1,
            min_stock=0,
        )
        s.add(product)
        s.flush()
        table_a = Table(table_number=_free_table_number(s))
        table_b = Table(table_number=_free_table_number(s))
        s.add_all([table_a, table_b])
        s.flush()
        order_a = Order(table_id=table_a.id, user_id=user.id, status="open")
        order_b = Order(table_id=table_b.id, user_id=user.id, status="open")
        s.add_all([order_a, order_b])
        s.flush()
        s.add(
            OrderItem(
                order_id=order_a.id,
                product_id=product.id,
                quantity=1,
                unit_price=5000,
                total_price=5000,
            )
        )
        s.add(
            OrderItem(
                order_id=order_b.id,
                product_id=product.id,
                quantity=1,
                unit_price=5000,
                total_price=5000,
            )
        )
        s.commit()
        user_id = str(user.id)
        order_a_id = str(order_a.id)
        order_b_id = str(order_b.id)
        product_id = str(product.id)
        category_id = str(category.id)
        table_a_id = str(table_a.id)
        table_b_id = str(table_b.id)

    token = create_access_token(user_id, "waiter")
    local = threading.local()

    def override_get_db() -> Iterator[Session]:
        session = Session(engine)
        local.session = session
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    statuses: list[int] = []
    barrier = threading.Barrier(2)

    def pay(order_id: str) -> None:
        barrier.wait()
        with TestClient(app) as client:
            response = client.post(
                f"/v1/orders/{order_id}/pay",
                json={"amount": 5000, "method": "cash"},
                cookies={"access_token": token},
            )
            statuses.append(response.status_code)

    threads = [
        threading.Thread(target=pay, args=(order_a_id,)),
        threading.Thread(target=pay, args=(order_b_id,)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    app.dependency_overrides.clear()

    assert sorted(statuses) == [200, 409], f"status inesperados: {statuses}"

    with Session(engine) as s:
        loaded = s.get(Product, uuid.UUID(product_id))
        assert loaded is not None
        assert loaded.stock == 0

    # --- Limpieza (best-effort) ---
    with Session(engine) as s:
        for oid in (order_a_id, order_b_id):
            s.execute(OrderItem.__table__.delete().where(OrderItem.order_id == uuid.UUID(oid)))
            order_obj = s.get(Order, uuid.UUID(oid))
            if order_obj is not None:
                s.delete(order_obj)
        for tid in (table_a_id, table_b_id):
            table_obj = s.get(Table, uuid.UUID(tid))
            if table_obj is not None:
                s.delete(table_obj)
        product_obj = s.get(Product, uuid.UUID(product_id))
        if product_obj is not None:
            s.delete(product_obj)
        category_obj = s.get(Category, uuid.UUID(category_id))
        if category_obj is not None:
            s.delete(category_obj)
        user_obj = s.get(User, uuid.UUID(user_id))
        if user_obj is not None:
            s.delete(user_obj)
        s.commit()
