"""Tests de recuperacion de password con codigo de un solo uso.

Flujo: el admin genera un codigo (10 min) para un usuario; desde el login
(sin sesion) se fija la password nueva con email + codigo. El codigo es de
un solo uso, expira y se invalida tras 5 intentos fallidos.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User


def _generate_code(
    client: TestClient, user: User, login: Callable[[str], None], admin: User
) -> dict:
    login(admin.email)
    response = client.post(f"/v1/users/{user.id}/reset-code")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["code"]) == 6 and body["code"].isdigit()
    return body


def _reset(client: TestClient, email: str, code: str, new_password: str = "nueva-secret-123"):
    return client.post(
        "/v1/auth/reset-password",
        json={"email": email, "code": code, "new_password": new_password},
    )


def test_reset_password_with_valid_code(
    client: TestClient,
    waiter_user: User,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    body = _generate_code(client, waiter_user, login, admin_user)
    client.cookies.clear()

    response = _reset(client, waiter_user.email, body["code"])
    assert response.status_code == 204, response.text

    ok = client.post(
        "/v1/auth/token", json={"email": waiter_user.email, "password": "nueva-secret-123"}
    )
    assert ok.status_code == 200
    old = client.post(
        "/v1/auth/token", json={"email": waiter_user.email, "password": "secret12345"}
    )
    assert old.status_code == 401


def test_reset_code_is_single_use(
    client: TestClient,
    waiter_user: User,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    body = _generate_code(client, waiter_user, login, admin_user)
    client.cookies.clear()
    assert _reset(client, waiter_user.email, body["code"]).status_code == 204
    assert _reset(client, waiter_user.email, body["code"], "otra-secret-999").status_code == 401


def test_reset_wrong_code_generic_error(
    client: TestClient,
    waiter_user: User,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    _generate_code(client, waiter_user, login, admin_user)
    client.cookies.clear()
    wrong = _reset(client, waiter_user.email, "000000")
    assert wrong.status_code == 401
    unknown = _reset(client, "nadie@blb.com", "000000")
    assert unknown.status_code == 401
    assert unknown.json()["detail"] == wrong.json()["detail"]


def test_reset_code_expires(
    client: TestClient,
    db_session: Session,
    waiter_user: User,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    from sqlalchemy import update

    from app.models.user import PasswordResetCode

    body = _generate_code(client, waiter_user, login, admin_user)
    db_session.execute(
        update(PasswordResetCode)
        .where(PasswordResetCode.user_id == waiter_user.id)
        .values(expires_at=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=1))
    )
    db_session.commit()
    client.cookies.clear()
    assert _reset(client, waiter_user.email, body["code"]).status_code == 401


def test_reset_code_invalidated_after_five_failures(
    client: TestClient,
    waiter_user: User,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    body = _generate_code(client, waiter_user, login, admin_user)
    client.cookies.clear()
    for _ in range(5):
        assert _reset(client, waiter_user.email, "111111").status_code == 401
    # Ni el codigo correcto funciona ya.
    assert _reset(client, waiter_user.email, body["code"]).status_code == 401


def test_new_code_invalidates_previous(
    client: TestClient,
    waiter_user: User,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    first = _generate_code(client, waiter_user, login, admin_user)
    second = _generate_code(client, waiter_user, login, admin_user)
    client.cookies.clear()
    if first["code"] != second["code"]:
        assert _reset(client, waiter_user.email, first["code"]).status_code == 401
    assert _reset(client, waiter_user.email, second["code"]).status_code == 204


def test_waiter_cannot_generate_reset_code(
    client: TestClient,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    login(waiter_user.email)
    response = client.post(f"/v1/users/{waiter_user.id}/reset-code")
    assert response.status_code == 403


def test_generate_code_unknown_user_404(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    import uuid

    login(admin_user.email)
    response = client.post(f"/v1/users/{uuid.uuid4()}/reset-code")
    assert response.status_code == 404
