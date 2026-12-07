"""Tests del cambio de contraseña del usuario autenticado."""

from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.models.user import User


def test_change_password_rejects_wrong_current_password(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Si la password actual no coincide, responde 401 y no cambia el hash."""
    login(admin_user.email)

    response = client.post(
        "/v1/auth/change-password",
        json={"current_password": "incorrecta123", "new_password": "nuevaClave123"},
    )

    assert response.status_code == 401
    # La password original sigue funcionando.
    assert (
        client.post(
            "/v1/auth/token",
            json={"email": admin_user.email, "password": "secret12345"},
        ).status_code
        == 200
    )


def test_change_password_rejects_weak_new_password(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """La nueva password debe tener al menos 8 caracteres."""
    login(admin_user.email)

    response = client.post(
        "/v1/auth/change-password",
        json={"current_password": "secret12345", "new_password": "corta"},
    )

    assert response.status_code == 422


def test_change_password_updates_hash(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Con la password actual correcta, la nueva queda activa y la vieja deja de valer."""
    login(admin_user.email)

    response = client.post(
        "/v1/auth/change-password",
        json={"current_password": "secret12345", "new_password": "nuevaClave123"},
    )
    assert response.status_code == 204

    old = client.post(
        "/v1/auth/token",
        json={"email": admin_user.email, "password": "secret12345"},
    )
    assert old.status_code == 401

    new = client.post(
        "/v1/auth/token",
        json={"email": admin_user.email, "password": "nuevaClave123"},
    )
    assert new.status_code == 200


def test_change_password_requires_auth(client: TestClient) -> None:
    """Sin cookie de sesion, el endpoint responde 401."""
    response = client.post(
        "/v1/auth/change-password",
        json={"current_password": "secret12345", "new_password": "nuevaClave123"},
    )
    assert response.status_code == 401
