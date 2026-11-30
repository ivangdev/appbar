# Changelog

Todas las versiones relevantes del POS Bar. Formato basado en *Keep a Changelog*.

## [1.6.0] — 2026-11-29

Hardening de arquitectura, mesas archivadas, UI en español y métricas en `/report`.

### Agregado
- **Errores estables**: todas las respuestas de error llevan `{"code", "detail"}`;
  sin SQL ni stack traces. Códigos: `validation_error`, `not_found`, `conflict`,
  `rate_limited`, etc.
- **Constraints de BD** para nombres de categoría y SKUs de producto únicos, y
  número de mesa único solo entre mesas activas (índice parcial).
- **Idempotencia de pagos**: header opcional `Idempotency-Key` en el cobro;
  reenviar la misma clave devuelve la misma respuesta sin duplicar el cargo.
- **Capas de servicios** `catalog.py` y `tables.py` ( Patrón ya usado en
  `orders.py`).
- **Mesas archivadas**: `tables.is_active`; pagar el total archiva la mesa y
  libera el número para crear otra sin gasto asociado. El historial queda intacto.
  `GET /tables?include_inactive=true` (admin) y `POST /tables/{id}/archive`.
- **Métricas en `/report`** (pestaña "Métricas", sin ruta nueva): KPIs de ventas
  netas, órdenes pagadas, ticket promedio y unidades; gráficas de ventas por día,
  categoría, producto y mesa; toggle "Ver tabla" y estado vacío.
- **Márgenes por rol**: costos y márgenes solo para admin y solo cuando hay
  costos reales cargados. Con `cost = 0` se muestran como no disponibles.
- **UI 100 % en español**: estados (`Abierta`, `Pagada`, `Libre`, `Ocupada`...),
  `Contraseña`, `Menú`, `Cerrar`, `Reportes`.
- Catálogo real cargado de forma idempotente (`infra/load_catalog.py`): 26
  productos y 3 categorías.

### Cambiado
- `specs/PDR.yaml` y `specs/openapi.yaml` a v1.6; tipos TS regenerados.
- Respuestas de pago, mesas y reportes derivadas del contrato.

### Verificado
- 104 tests backend, 29 tests frontend, 25 E2E (escritorio + móvil), 3 skipped.
- `ruff`, `ruff format`, `mypy --strict`, `eslint`, `next build`, `gen:types`.
- Migración `f838242d6314` aplicada; catálogo verificado por API.

## [1.5.1] — 2026-11-29

UX/UI: responsive, modo oscuro y tokens semánticos.

### Agregado
- Sección `ux_ui` en `specs/PDR.yaml` con requisitos de responsive, tema y contraste.
- Store de tema (`light` / `dark` / `system`) con persistencia en `localStorage` y script
  inline anti-FOUC.
- Toggle de tema Sol/Luna en el Nav (escritorio y móvil).
- Nav colapsable: drawer en móvil, iconos en tablet, icono+texto en escritorio.
- Tablas de Admin, Reportes e Inventario envueltas en scroll horizontal para móvil.
- Tap targets ≥ 44 px en botones de cantidad, pago y cierre de orden.
- Tests E2E de tema (desktop + móvil) y de responsive (nav móvil, scroll de tablas,
  tap targets).

### Cambiado
- Migración completa de colores hardcodeados (`slate-*`, `red-*`, `green-*`, etc.)
  a tokens semánticos de Tailwind v4 (`bg-card`, `text-muted-foreground`, etc.).
- `components/ui/card.tsx` y `badge.tsx` ahora heredan el tema oscuro.

### Verificado
- 89 tests backend, 29 tests frontend, 15 E2E (escritorio + móvil), 3 skipped por diseño.
- `ruff`, `ruff format`, `mypy --strict`, `eslint`, `tsc --noEmit`, `next build`.

## [1.5.0] — 2026-11-27

Inventario simple (post-MVP).

### Agregado
- `products.stock` (nullable) y `products.min_stock` con migración y constraints.
- Descuento automático de stock al cobrar (`UPDATE ... WHERE stock >= qty`) y
  restauración al anular un pago.
- `409 Conflict` cuando no hay stock suficiente, sin descontar parcialmente.
- `GET /reports/low-stock` para listar productos con stock bajo (solo admin).
- Admin puede editar stock y mínimo; el mesero no ve estos campos.
- Pestaña "Inventario" en el frontend con alertas de stock bajo.
- Tests de inventario y concurrencia de stock (dos órdenes compiten por la
  última unidad).

### Verificado
- 89 tests backend, 21 tests frontend, 10 E2E (escritorio + móvil).
- `ruff`, `ruff format`, `mypy --strict`, `eslint`, `tsc --noEmit`, `next build`.
- `pip-audit` = 0, `npm audit --omit=dev` = 0, `gitleaks` = 0.

## [1.0.0] — 2026-11-18

Primera versión de producción (MVP).

### Agregado
- Autenticación con JWT en cookie HttpOnly, Argon2id y rate limiting en login/pagos/reportes.
- Tablero de mesas en tiempo real por WebSocket autenticado por cookie.
- Órdenes: items, notas, cantidades, cierre, cancelación e historial con filtro por fecha.
- Pagos parciales por ítem/cantidad, pago total y anulación de abonos con auditoría
  (`cancelled_at`, `cancelled_by`).
- Reporte diario en `America/Bogota` con exportación CSV.
- Administración de categorías, productos, mesas y usuarios (incluye reset de password).
- Endpoints `/health` y `/health/ready` y validación de configuración de producción.
- Specs sincronizadas: PDR 1.4 y OpenAPI 1.4.0 con tipos TS generados.
- CI con PostgreSQL: lint, tipos, tests, build, contrato OpenAPI, auditoría de
  dependencias de producción y E2E con Docker Compose.
- E2E de flujo completo, WebSocket con dos sesiones, exportación CSV y viewport móvil.
- Scripts de backup/restore de PostgreSQL y guía de despliegue (incluye acceso por VPN).

### Corregido
- Limpieza de notas de ítems (`null`) y bloqueo de mesas por órdenes cerradas vacías.
- WebSocket same-origin cuando `NEXT_PUBLIC_API_URL` está vacío.
- Protección del último administrador activo y del propio usuario.
- Actualización de Next.js 16.4.0 → 16.4.6 (advisory de seguridad).
- Dependencias: `shadcn` movido a desarrollo; `npm audit --omit=dev` queda en 0.

### Verificado
- 74 tests backend, 11 tests frontend, 10 E2E (escritorio + móvil) contra el stack Docker.
- `ruff`, `mypy --strict`, `eslint`, `tsc --noEmit`, `next build` y generación de tipos.
- Backup y restore reales sobre PostgreSQL 16.
