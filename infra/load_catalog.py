#!/usr/bin/env python3
"""Carga idempotente del catálogo de productos en Bolirana Los Bros.

Uso:
    export POSBAR_URL="https://spas-decorating-jul-blonde.trycloudflare.com"
    export POSBAR_ADMIN_EMAIL="admin@boliranalosbros.com"
    export POSBAR_ADMIN_PASSWORD="admin12345"
    python3 infra/load_catalog.py

El script crea categorías y productos si no existen. Si un producto ya existe
pero su precio cambió, lo actualiza con PATCH. Reejecutarlo no genera
duplicados.

Requisitos: Python 3.10+ (solo librería estándar).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE_URL = os.environ.get("POSBAR_URL", "").rstrip("/")
ADMIN_EMAIL = os.environ.get("POSBAR_ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.environ.get("POSBAR_ADMIN_PASSWORD", "")

# Catálogo real acordado con el cliente.
# Precios en pesos COP enteros (sin centavos).
CATALOG: dict[str, list[tuple[str, int]]] = {
    "Cervezas": [
        ("Andina", 3000),
        ("Poker", 3500),
        ("Aguila", 3500),
        ("Costeña", 3500),
        ("Coronita", 4500),
        ("Aguila light", 4000),
        ("Club Colombia", 5000),
        ("Poker lata", 4000),
        ("Aguila lata", 4000),
        ("Budweiser", 4500),
    ],
    "Aguardiente": [
        ("1/2 Amarillo", 40000),
        ("Botella Amarillo", 80000),
        ("1/2 Antioqueño", 45000),
        ("1/2 Nectar", 40000),
        ("1/4 Nectar", 23000),
        ("Botella Nectar tapa azul", 65000),
    ],
    "Otros": [
        ("Four loko", 22000),
        ("Cuates", 7000),
        ("Cola y pola", 4000),
        ("Gatorade", 5000),
        ("Hidralite", 7000),
        ("Agua", 3000),
        ("Coca cola", 2800),
        ("Cigarrillos", 1500),
        ("Todo Rico", 4500),
        ("Bonfiest", 6000),
    ],
}


def _fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        _fail(f"Variable de entorno {name} no definida.")
    return value


def _normalize(text: str) -> str:
    return text.strip().casefold()


class CatalogLoader:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(CookieJar()),
        )

    def _request(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
    ) -> dict | list | None:
        url = f"{self.base_url}{path}"
        data = (
            json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        )
        headers = {"Content-Type": "application/json; charset=utf-8"} if data else {}
        req = urllib.request.Request(
            url,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with self.opener.open(req, timeout=30) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"{method} {path} falló con {exc.code}: {body[:200]}") from exc

    def login(self, email: str, password: str) -> None:
        self._request(
            "POST",
            "/api/v1/auth/token",
            {"email": email, "password": password},
        )

    def list_categories(self) -> list[dict]:
        result = self._request("GET", "/api/v1/categories")
        if not isinstance(result, list):
            raise RuntimeError("GET /categories no devolvió una lista")
        return result

    def create_category(self, name: str, sort_order: int) -> dict:
        result = self._request(
            "POST",
            "/api/v1/categories",
            {"name": name, "sort_order": sort_order},
        )
        if not isinstance(result, dict):
            raise RuntimeError("POST /categories no devolvió un objeto")
        return result

    def list_products(self) -> list[dict]:
        result = self._request("GET", "/api/v1/products")
        if not isinstance(result, list):
            raise RuntimeError("GET /products no devolvió una lista")
        return result

    def create_product(
        self,
        name: str,
        category_id: str,
        price: int,
    ) -> dict:
        result = self._request(
            "POST",
            "/api/v1/products",
            {
                "name": name,
                "category_id": category_id,
                "price": price,
                "cost": 0,
                "sku": None,
                "stock": None,
                "min_stock": 0,
            },
        )
        if not isinstance(result, dict):
            raise RuntimeError("POST /products no devolvió un objeto")
        return result

    def update_product_price(self, product_id: str, price: int) -> dict:
        result = self._request(
            "PATCH",
            f"/api/v1/products/{product_id}",
            {"price": price},
        )
        if not isinstance(result, dict):
            raise RuntimeError("PATCH /products no devolvió un objeto")
        return result


def main() -> int:
    base_url = _require_env("POSBAR_URL")
    email = _require_env("POSBAR_ADMIN_EMAIL")
    password = _require_env("POSBAR_ADMIN_PASSWORD")

    loader = CatalogLoader(base_url)
    loader.login(email, password)
    print("Login exitoso.")

    categories = loader.list_categories()
    products = loader.list_products()

    categories_by_name = {_normalize(c["name"]): c for c in categories}

    created_categories = 0
    created_products = 0
    updated_products = 0
    unchanged = 0

    for order, (category_name, items) in enumerate(CATALOG.items(), start=1):
        key = _normalize(category_name)
        category = categories_by_name.get(key)
        if category is None:
            category = loader.create_category(category_name, sort_order=order)
            categories_by_name[key] = category
            created_categories += 1
            print(f"+ categoría: {category_name}")

        category_id = category["id"]
        products_by_name = {
            _normalize(p["name"]): p for p in products if p.get("category_id") == category_id
        }

        for product_name, price in items:
            product_key = _normalize(product_name)
            existing = products_by_name.get(product_key)
            if existing is None:
                loader.create_product(product_name, category_id, price)
                created_products += 1
                print(f"+ producto: {product_name} (${price:,})")
            elif existing.get("price") != price:
                old_price = existing.get("price")
                loader.update_product_price(existing["id"], price)
                updated_products += 1
                print(f"~ producto: {product_name} (${old_price:,} -> ${price:,})")
            else:
                unchanged += 1
                print(f"= producto: {product_name} (${price:,})")

    print(
        f"\nResumen: {created_categories} categorías creadas, "
        f"{created_products} productos creados, "
        f"{updated_products} precios actualizados, "
        f"{unchanged} sin cambios."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
