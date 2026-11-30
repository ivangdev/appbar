"""Tests del WebSocket del tablero de mesas (auth por cookie + Origin)."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.core.security import ACCESS_COOKIE_NAME
from app.models.user import User


def test_websocket_requires_auth(client: TestClient) -> None:
    """Sin cookie, la conexion se rechaza (close 1008)."""
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws/tables"),
    ):
        pass


def test_websocket_rejects_invalid_token(client: TestClient) -> None:
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(
            "/ws/tables", headers={"cookie": f"{ACCESS_COOKIE_NAME}=no-es-jwt"}
        ),
    ):
        pass


def test_websocket_accepts_valid_cookie(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Con cookie valida, la conexion se acepta (no lanza)."""
    login(admin_user.email)
    token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert token

    with client.websocket_connect(
        "/ws/tables", headers={"cookie": f"{ACCESS_COOKIE_NAME}={token}"}
    ):
        # Si llegamos aqui sin excepcion, el handshake fue aceptado.
        assert True


def test_websocket_rejects_disallowed_origin(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Un Origin distinto al origen permitido cierra la conexion con 1008."""
    login(admin_user.email)
    token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert token

    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(
            "/ws/tables",
            headers={
                "cookie": f"{ACCESS_COOKIE_NAME}={token}",
                "origin": "https://evil.com",
            },
        ),
    ):
        pass


def test_websocket_allows_configured_origin(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un Origin incluido en WS_ALLOWED_ORIGINS es aceptado."""
    monkeypatch.setattr(settings, "WS_ALLOWED_ORIGINS", "https://app.boliranalosbros.com")
    login(admin_user.email)
    token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert token

    with client.websocket_connect(
        "/ws/tables",
        headers={
            "cookie": f"{ACCESS_COOKIE_NAME}={token}",
            "origin": "https://app.boliranalosbros.com",
        },
    ):
        assert True


def test_websocket_requires_origin_in_production(
    client: TestClient,
    admin_user: User,
    login: Callable[[str], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """En produccion, un handshake sin Origin se rechaza."""
    monkeypatch.setattr(settings, "APP_ENV", "production")
    login(admin_user.email)
    token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert token

    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws/tables", headers={"cookie": f"{ACCESS_COOKIE_NAME}={token}"}),
    ):
        pass


def test_websocket_receives_order_event(
    client: TestClient,
    menu: dict[str, object],
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Abrir una orden difunde un evento a los clientes conectados."""
    table = menu["table"]
    assert isinstance(table, dict)

    login(waiter_user.email)
    token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert token

    with client.websocket_connect(
        "/ws/tables", headers={"cookie": f"{ACCESS_COOKIE_NAME}={token}"}
    ) as ws:
        response = client.post("/v1/orders", json={"table_id": table["id"]})
        assert response.status_code == 201

        event = ws.receive_json()
        assert event["type"] in {"new_order", "table_status_update"}
        assert event["data"]["table_id"] == table["id"]


def test_logout_closes_user_websocket(
    client: TestClient, admin_user: User, login: Callable[[str], None]
) -> None:
    """Al cerrar sesion, el servidor cierra las conexiones WS de ese usuario."""
    login(admin_user.email)
    token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert token

    with client.websocket_connect(
        "/ws/tables", headers={"cookie": f"{ACCESS_COOKIE_NAME}={token}"}
    ) as ws:
        response = client.post("/v1/auth/logout")
        assert response.status_code == 204

        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_logout_does_not_close_other_user_websocket(
    client: TestClient,
    admin_user: User,
    waiter_user: User,
    login: Callable[[str], None],
) -> None:
    """Cerrar sesion de un usuario no afecta las conexiones de otros usuarios."""
    login(admin_user.email)
    admin_token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert admin_token

    login(waiter_user.email)
    waiter_token = client.cookies.get(ACCESS_COOKIE_NAME)
    assert waiter_token

    with (
        client.websocket_connect(
            "/ws/tables", headers={"cookie": f"{ACCESS_COOKIE_NAME}={admin_token}"}
        ) as admin_ws,
        client.websocket_connect(
            "/ws/tables", headers={"cookie": f"{ACCESS_COOKIE_NAME}={waiter_token}"}
        ) as waiter_ws,
    ):
        # Volvemos a la cookie del admin para hacer logout como admin.
        client.cookies.set(ACCESS_COOKIE_NAME, admin_token)
        response = client.post("/v1/auth/logout")
        assert response.status_code == 204

        with pytest.raises(WebSocketDisconnect):
            admin_ws.receive_json()

        # El mesero sigue conectado: su WS no se cerro.
        waiter_ws.send_text("ping")
