"""Tests del rate limiting (slowapi) en el endpoint de login."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.constants import AUTH_RATE_LIMIT
from app.core.rate_limit import limiter


@pytest.fixture
def limited_client(client: TestClient) -> Generator[TestClient, None, None]:
    """Reactiva el limiter solo para este test y limpia el contador al final."""
    limiter.reset()
    limiter.enabled = True
    yield client
    limiter.enabled = False
    limiter.reset()


def test_login_rate_limited(limited_client: TestClient) -> None:
    """Tras superar el limite de intentos, el login responde 429."""
    limit = int(AUTH_RATE_LIMIT.split("/")[0])
    payload = {"email": "nadie@ejemplo.com", "password": "malapassword"}

    for _ in range(limit):
        response = limited_client.post("/v1/auth/token", json=payload)
        assert response.status_code == 401

    blocked = limited_client.post("/v1/auth/token", json=payload)
    assert blocked.status_code == 429


def test_login_rate_limit_ignores_spoofed_xff(
    limited_client: TestClient,
) -> None:
    """Un atacante que rota X-Forwarded-For no evade el bucket por IP real."""
    limit = int(AUTH_RATE_LIMIT.split("/")[0])
    payload = {"email": "nadie@ejemplo.com", "password": "malapassword"}

    for i in range(limit):
        # X-Forwarded-For cambia en cada peticion; X-Real-IP no viene de un proxy de confianza.
        response = limited_client.post(
            "/v1/auth/token",
            json=payload,
            headers={"X-Forwarded-For": f"1.2.3.{i}"},
        )
        assert response.status_code == 401

    blocked = limited_client.post(
        "/v1/auth/token",
        json=payload,
        headers={"X-Forwarded-For": "9.9.9.9"},
    )
    assert blocked.status_code == 429
