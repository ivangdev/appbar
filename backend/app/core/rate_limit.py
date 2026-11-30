"""Rate limiting (slowapi) para la API.

Expone un unico `limiter` (key por IP real) que se registra en `main.py` y se
usa como decorador en endpoints sensibles.

La IP real la fija el proxy (Caddy) en `X-Real-IP`; el backend ignora
`X-Forwarded-For` enviado por el cliente, que puede ser falsificado. Por eso en
produccion solo deben poder llegar al backend los proxies de confianza
(Caddy/Next); el puerto 8000 no debe estar expuesto directamente a Internet.

Los limites son por-ruta (no hay limite global por defecto) para no penalizar
la operacion normal del POS. En produccion con multiples replicas conviene un
backend compartido (Redis); para un solo proceso el storage en memoria basta.
"""

from __future__ import annotations

import ipaddress

from fastapi import Request
from slowapi import Limiter

from app.core.config import settings
from app.core.constants import (
    AUTH_RATE_LIMIT,
    DEFAULT_RATE_LIMIT,
    READ_ONLY_RATE_LIMIT,
    WRITE_RATE_LIMIT,
)

_TRUSTED_PROXY_NETWORKS: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
)


def _host_is_trusted_proxy(host: str | None) -> bool:
    """True si el host inmediato pertenece a una red privada/proxy de confianza."""
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(addr in net for net in _TRUSTED_PROXY_NETWORKS)


def _remote_ip(request: Request) -> str:
    """Devuelve la IP del cliente real.

    - Si el proxy de confianza envio `X-Real-IP`, lo usa.
    - En cualquier otro caso usa la IP del peer (request.client.host).
    - Nunca usa `X-Forwarded-For`, que puede ser manipulado por el cliente.
    """
    x_real_ip = request.headers.get("x-real-ip")
    if x_real_ip and _host_is_trusted_proxy(request.client.host if request.client else None):
        return x_real_ip.strip()

    if request.client and request.client.host:
        return request.client.host
    return "unknown"


limiter = Limiter(
    key_func=_remote_ip,
    enabled=settings.RATE_LIMIT_ENABLED,
)

__all__ = [
    "limiter",
    "AUTH_RATE_LIMIT",
    "DEFAULT_RATE_LIMIT",
    "READ_ONLY_RATE_LIMIT",
    "WRITE_RATE_LIMIT",
]
