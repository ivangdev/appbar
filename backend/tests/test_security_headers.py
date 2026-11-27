"""Tests de seguridad HTTP: flags de la cookie de sesión y cabeceras.

Las cabeceras de seguridad del borde (HSTS, nosniff, X-Frame-Options) las
establece Caddy en producción (`infra/Caddyfile`), no FastAPI; se verifican con
`infra/smoke.sh`. Aquí se cubre lo que emite el backend: los flags de la cookie
de sesión.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.models.user import User


def _login_cookie(client: TestClient, email: str) -> str:
    response = client.post(
        "/v1/auth/token",
        json={"email": email, "password": "secret12345"},
    )
    assert response.status_code == 200
    return response.headers.get("set-cookie", "")


def test_login_cookie_flags(
    client: TestClient,
    admin_user: User,
) -> None:
    cookie = _login_cookie(client, admin_user.email)

    # El token nunca es accesible desde JavaScript.
    assert "HttpOnly" in cookie
    # Anti-CSRF: la cookie solo viaja en navegación del mismo sitio.
    assert "samesite=lax" in cookie.lower()
    assert "Path=/" in cookie
    # Expiración de la sesión (24 h por defecto).
    assert "Max-Age=86400" in cookie


def test_login_cookie_not_secure_in_development(
    client: TestClient,
    admin_user: User,
) -> None:
    """En desarrollo (COOKIE_SECURE=False) no debe llevar el flag Secure."""
    cookie = _login_cookie(client, admin_user.email)
    assert "Secure" not in cookie


def test_logout_clears_cookie(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
) -> None:
    login(admin_user.email)
    response = client.post("/v1/auth/logout")
    assert response.status_code == 204
    cookie = response.headers.get("set-cookie", "")
    # Expira la cookie de inmediato.
    assert "access_token=" in cookie
    assert "Max-Age=0" in cookie or "expires=" in cookie.lower()
