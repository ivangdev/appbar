"""Property-based tests de las invariantes de dinero (Hypothesis).

Estrategia: construir ordenes arbitrarias (items + pagos, algunos cancelados)
y verificar que `apply_payment_state` siempre deja el sistema consistente:

- `amount_paid == suma de pagos vigentes` (los cancelados no suman).
- `remaining == total_amount - amount_paid` y `remaining >= 0`.
- Estado de la orden y de la mesa siempre coherentes:
  paid -> mesa libre; parcial/sin pagos -> mesa ocupada.
- `paid_at` solo se establece cuando la orden queda pagada.
"""

from __future__ import annotations

import datetime as dt
import uuid

from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.enums import OrderStatus, TableStatus
from app.models.order import Order, OrderItem
from app.models.payment import Payment
from app.models.table import Table
from app.services.orders import apply_payment_state, remaining_of

PRICES = st.integers(min_value=500, max_value=50_000)
QUANTITIES = st.integers(min_value=1, max_value=6)
CANCELLED_AT = st.none() | st.just(dt.datetime(2026, 1, 1, tzinfo=dt.UTC))


def _make_order(
    items: list[tuple[int, int]],
    payment_shares: list[tuple[int, bool]],
    start_status: str,
) -> tuple[Order, Table]:
    """Orden en memoria (sin BD) con items y pagos proporcionales al total."""
    order = Order()
    order.id = uuid.uuid4()
    order.status = start_status
    order.subtotal = 0
    order.total_amount = 0
    order.amount_paid = 0
    order.paid_at = dt.datetime(2026, 1, 1, tzinfo=dt.UTC) if start_status == "paid" else None
    order.items = [
        OrderItem(
            product_id=uuid.uuid4(),
            quantity=quantity,
            paid_quantity=0,
            unit_price=price,
            total_price=quantity * price,
        )
        for quantity, price in items
    ]

    total = sum(q * p for q, p in items)
    # Pagos repartidos sin exceder el total (la API no permite pagar de mas).
    remaining = total
    payments: list[Payment] = []
    for share, cancelled in payment_shares:
        if remaining <= 0:
            break
        amount = min(remaining, max(1, share))
        payments.append(
            Payment(
                amount=amount,
                method="cash",
                cancelled_at=dt.datetime(2026, 1, 1, tzinfo=dt.UTC) if cancelled else None,
            )
        )
        if not cancelled:
            remaining -= amount
    order.payments = payments

    table = Table()
    table.id = uuid.uuid4()
    table.table_number = 1
    table.status = TableStatus.OCCUPIED.value
    return order, table


@settings(max_examples=200, deadline=None)
@given(
    items=st.lists(st.tuples(QUANTITIES, PRICES), max_size=4),
    payment_shares=st.lists(
        st.tuples(st.integers(min_value=1, max_value=100_000), st.booleans()),
        max_size=4,
    ),
    start_status=st.sampled_from(
        [
            OrderStatus.OPEN.value,
            OrderStatus.CLOSED.value,
            OrderStatus.PARTIALLY_PAID.value,
        ]
    ),
)
def test_payment_state_invariants(
    items: list[tuple[int, int]],
    payment_shares: list[tuple[int, bool]],
    start_status: str,
) -> None:
    order, table = _make_order(items, payment_shares, start_status)
    total = sum(q * p for q, p in items)

    apply_payment_state(order, table)

    # 1) Lo pagado es exactamente la suma de pagos vigentes.
    vigente = sum(p.amount for p in order.payments if p.cancelled_at is None)
    assert order.amount_paid == vigente
    assert order.total_amount == total

    # 2) El saldo nunca es negativo y es total menos pagado.
    assert remaining_of(order) >= 0
    assert remaining_of(order) == order.total_amount - order.amount_paid

    # 3) Estado y mesa coherentes con lo pagado.
    if total > 0 and order.amount_paid == total:
        assert order.status == OrderStatus.PAID.value
        assert table.status == TableStatus.FREE.value
        assert order.paid_at is not None
    elif order.amount_paid > 0:
        assert order.status == OrderStatus.PARTIALLY_PAID.value
        assert table.status == TableStatus.OCCUPIED.value
        assert order.paid_at is None
    elif start_status in (OrderStatus.PAID.value, OrderStatus.PARTIALLY_PAID.value):
        # Se anularon todos los pagos: vuelve a closed, mesa ocupada.
        assert order.status == OrderStatus.CLOSED.value
        assert table.status == TableStatus.OCCUPIED.value
        assert order.paid_at is None
    else:
        assert order.status == start_status
        assert table.status == TableStatus.OCCUPIED.value
