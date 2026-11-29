"""Tests de integracion del catalogo (categorias y productos)."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User


def _unique_name(prefix: str = "Categoria") -> str:
    return f"{prefix} {uuid.uuid4().hex[:8]}"


def _create_category(client: TestClient, name: str | None = None) -> dict[str, object]:
    name = name or _unique_name("Cervezas")
    response = client.post("/v1/categories", json={"name": name, "sort_order": 1})
    assert response.status_code == 201
    return response.json()


def test_create_category_admin(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    body = _create_category(client)
    assert body["name"].startswith("Cervezas")
    assert body["is_active"] is True


def test_create_category_forbidden_for_waiter(
    client: TestClient, waiter_user: User, login: Callable[[str], None]
) -> None:
    login(waiter_user.email)
    response = client.post("/v1/categories", json={"name": "Licores"})
    assert response.status_code == 403


def test_create_category_duplicate_conflict(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    duplicate_name = _unique_name("Cocteles")
    _create_category(client, duplicate_name)
    response = client.post("/v1/categories", json={"name": duplicate_name})
    assert response.status_code == 409


def test_delete_category_is_soft(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    category = _create_category(client, "Snacks")
    assert client.delete(f"/v1/categories/{category['id']}").status_code == 204

    # admin la sigue viendo (inactiva); el mesero no.
    admin_list = client.get("/v1/categories").json()
    assert any(c["id"] == category["id"] for c in admin_list)


def test_create_product_admin(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    suffix = uuid.uuid4().hex[:8].upper()
    category = _create_category(client, f"Cervezas {suffix}")
    response = client.post(
        "/v1/products",
        json={
            "name": f"Poker {suffix}",
            "category_id": category["id"],
            "price": 5000,
            "cost": 3000,
            "sku": f"POK-{suffix}",
        },
    )
    assert response.status_code == 201
    assert response.json()["cost"] == 3000


def test_product_cost_hidden_from_waiter(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
    db_session: Session,
) -> None:
    # admin crea categoria y producto
    login(admin_user.email)
    category = _create_category(client)
    created = client.post(
        "/v1/products",
        json={"name": "Aguila", "category_id": category["id"], "price": 4000, "cost": 2500},
    ).json()
    client.post("/v1/auth/logout")

    # mesero: no debe ver cost (la lista puede tener productos de otros tests)
    login(waiter_user.email)
    products = client.get("/v1/products").json()
    mine = next(p for p in products if p["id"] == created["id"])
    assert mine["price"] == 4000
    assert "cost" not in mine


def test_admin_sees_cost(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    suffix = uuid.uuid4().hex[:8]
    category = _create_category(client, f"Cervezas {suffix}")
    created = client.post(
        "/v1/products",
        json={
            "name": f"Aguila {suffix}",
            "category_id": category["id"],
            "price": 4000,
            "cost": 2500,
        },
    ).json()
    products = client.get("/v1/products").json()
    mine = next(p for p in products if p["id"] == created["id"])
    assert mine["cost"] == 2500


def test_waiter_only_sees_active_products(
    client: TestClient, admin_user: User, waiter_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    category = _create_category(client)
    created = client.post(
        "/v1/products",
        json={"name": "Aguila", "category_id": category["id"], "price": 4000},
    ).json()
    client.delete(f"/v1/products/{created['id']}")
    client.post("/v1/auth/logout")

    login(waiter_user.email)
    ids = [p["id"] for p in client.get("/v1/products").json()]
    assert created["id"] not in ids


def test_patch_category(client: TestClient, admin_user: User, login: Callable[[str], None]) -> None:
    login(admin_user.email)
    suffix = uuid.uuid4().hex[:8]
    category = _create_category(client, f"Cervezas {suffix}")

    response = client.patch(
        f"/v1/categories/{category['id']}",
        json={"name": f"Cervezas Artesanales {suffix}", "sort_order": 7},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == f"Cervezas Artesanales {suffix}"
    assert body["sort_order"] == 7


def test_patch_product_and_reactivate(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    login(admin_user.email)
    suffix = uuid.uuid4().hex[:8].upper()
    category = _create_category(client, f"Cervezas {suffix}")
    created = client.post(
        "/v1/products",
        json={
            "name": f"Aguila {suffix}",
            "category_id": category["id"],
            "price": 4000,
            "cost": 2500,
            "sku": f"AGU-{suffix}",
        },
    ).json()

    response = client.patch(
        f"/v1/products/{created['id']}",
        json={"price": 4500, "sku": None, "is_active": False},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["price"] == 4500
    assert body["sku"] is None
    assert body["is_active"] is False
