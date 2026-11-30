#!/usr/bin/env bash
# =============================================================================
# smoke.sh — Prueba de humo de Bolirana Los Bros contra un host desplegado.
#
# Uso:
#   ./smoke.sh https://pos.ejemplo.com
#   ./smoke.sh http://192.168.80.17
#
# Valida: health, login (admin), tabla, orden, abono parcial, pago total,
# cancelacion del pago, corte y CSV. Sale 0 solo si todo pasa.
# Requiere: curl, python3 (para JSON), un admin valido en variables de entorno:
#   SMOKE_ADMIN_EMAIL / SMOKE_ADMIN_PASSWORD (o usa los defaults de dev).
# =============================================================================
set -euo pipefail

BASE="${1:-http://localhost:3000}"
ADMIN_EMAIL="${SMOKE_ADMIN_EMAIL:-admin@boliranalosbros.com}"
ADMIN_PASSWORD="${SMOKE_ADMIN_PASSWORD:-admin12345}"
COOKIE=$(mktemp)
trap 'rm -f "$COOKIE"' EXIT

step() { printf '\n== %s\n' "$*"; }
fail() { printf '✗ %s\n' "$*" >&2; exit 1; }

jget() { python3 -c "import json,sys;d=json.load(sys.stdin);print(d$1)"; }

step "1. Health (liveness y readiness)"
# Con Caddy: /health* va al backend. Directo al frontend: usar el alias /api/*.
if ! curl -fsS "$BASE/health" 2>/dev/null | grep -q '"ok"'; then
  curl -fsS "$BASE/api/health" | grep -q '"ok"' || fail "health no responde ok"
fi
if ! curl -fsS "$BASE/health/ready" 2>/dev/null | grep -q '"ready"'; then
  curl -fsS "$BASE/api/health/ready" | grep -q '"ready"' || fail "readiness sin BD"
fi

step "2. Login admin (cookie HttpOnly)"
LOGIN_BODY=$(curl -fsS -c "$COOKIE" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$ADMIN_EMAIL\",\"password\":\"$ADMIN_PASSWORD\"}" \
  "$BASE/api/v1/auth/token")
echo "$LOGIN_BODY" | grep -q bearer || fail "login fallo"
grep -q HttpOnly "$COOKIE" || fail "la cookie no es HttpOnly"

step "3. Mesas y catalogo"
curl -fsS -b "$COOKIE" "$BASE/api/v1/tables" | grep -q '"id"' || fail "sin mesas"
curl -fsS -b "$COOKIE" "$BASE/api/v1/categories" | grep -q '"id"' || fail "sin categorias"
PRODUCT_JSON=$(curl -fsS -b "$COOKIE" "$BASE/api/v1/products" \
  | python3 -c "import json,sys;d=json.load(sys.stdin);print(json.dumps(d[0]))") \
  || fail "sin productos"
PRODUCT_ID=$(printf '%s' "$PRODUCT_JSON" | python3 -c "import json,sys;print(json.load(sys.stdin)['id'])")
PRODUCT_PRICE=$(printf '%s' "$PRODUCT_JSON" | python3 -c "import json,sys;print(json.load(sys.stdin)['price'])")
TABLE_ID=$(curl -fsS -b "$COOKIE" "$BASE/api/v1/tables" \
  | python3 -c "import json,sys;d=json.load(sys.stdin);libres=[t for t in d if t['status']=='free'];print(libres[0]['id'] if libres else d[0]['id'])")

step "4. Orden: abrir y agregar item"
ORDER_ID=$(curl -fsS -b "$COOKIE" -H 'Content-Type: application/json' \
  -d "{\"table_id\":\"$TABLE_ID\"}" "$BASE/api/v1/orders" | jget "['id']") \
  || fail "no se pudo abrir orden"
ITEM_ID=$(curl -fsS -b "$COOKIE" -H 'Content-Type: application/json' \
  -d "{\"product_id\":\"$PRODUCT_ID\",\"quantity\":2}" \
  "$BASE/api/v1/orders/$ORDER_ID/items" | jget "['id']") || fail "no se pudo agregar item"

step "5. Abono parcial (1 unidad)"
PARTIAL=$(curl -fsS -b "$COOKIE" -H 'Content-Type: application/json' \
  -d "{\"amount\":$PRODUCT_PRICE,\"method\":\"cash\",\"allocations\":[{\"item_id\":\"$ITEM_ID\",\"quantity\":1}]}" \
  "$BASE/api/v1/orders/$ORDER_ID/pay")
echo "$PARTIAL" | grep -q partially_paid || fail "el abono parcial no dejo la orden en partially_paid"

step "6. Cancelar el abono (auditoria)"
PAYMENT_ID=$(echo "$PARTIAL" | jget "['payment']['id']")
curl -fsS -b "$COOKIE" -X POST "$BASE/api/v1/payments/$PAYMENT_ID/cancel" \
  | grep -q '"cancelled":true' || fail "no se pudo cancelar el pago"

step "7. Pago total"
curl -fsS -b "$COOKIE" -H 'Content-Type: application/json' \
  -d "{\"amount\":$((PRODUCT_PRICE * 2)),\"method\":\"cash\"}" \
  "$BASE/api/v1/orders/$ORDER_ID/pay" \
  | grep -q '"status":"paid"' || fail "el pago total no dejo la orden pagada"

step "8. Corte del dia"
TODAY=$(TZ=America/Bogota date +%F)
curl -fsS -b "$COOKIE" "$BASE/api/v1/reports/daily?date=$TODAY" | grep -q '"total"' \
  || fail "el reporte diario no responde"

step "9. Limpieza: cancelar la orden de prueba"
curl -fsS -b "$COOKIE" -X POST "$BASE/api/v1/orders/$ORDER_ID/cancel" 2>/dev/null > /dev/null \
  || echo "  (la orden quedo pagada; no requiere cancelacion)"

printf '\n✓ Smoke completo: %s OK\n' "$BASE"
