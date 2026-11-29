# Changelog

Todas las versiones relevantes del POS Bar. Formato basado en *Keep a Changelog*.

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
