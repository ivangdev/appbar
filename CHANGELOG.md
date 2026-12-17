# Changelog

Todas las versiones relevantes de Bolirana Los Bros. Formato basado en *Keep a Changelog*.

## [Sin publicar] — corte del día manual (día operativo)

### Añadido
- **Día operativo**: el corte diario, las métricas y el historial agrupan por la
  noche en que abrió el bar, no por día calendario (America/Bogota). Las ventas
  pagadas entre medianoche y las 06:00 cuentan en la noche anterior.
- `POST /v1/reports/business-day/close` (admin/mesero): registra el cierre manual
  del día en el instante actual (`day_closures`, con autor); 409 si ya cerró.
  `POST /v1/reports/business-day/{date}/reopen` (solo admin) lo deshace.
- Sin cierre manual, el período cierra automático a las 06:00
  (`BUSINESS_DAY_CUTOFF_HOUR`, configurable).
- `GET /reports/daily` suma `period_start`, `period_end`, `closed_at`,
  `closed_by_name` y `pending_orders` (mesas sin pagar del período: quedan
  pendientes, no suman; al pagarse cuentan en el día del pago).
- UI: rango real del período, botón «Cerrar el día» con lista de pendientes,
  tarjeta de pendientes, CSV con rango/cierre/pendientes, e insignia
  «Pendiente (día)» en mesas ocupadas de noches anteriores.

### Corregido
- La UI no ofrece «Cerrar el día» si el día en curso aún no tiene actividad
  (evita cerrar por error una tarde sin ventas y correr la noche siguiente).
- La API rechaza cerrar días pasados o futuros (solo el día operativo en curso).
- Contraste AA de la insignia «Pendiente» en el tablero (axe WCAG 2 AA).

### Tests
- `backend/tests/test_business_day.py` (14 casos), `tests/utils.test.ts` y
  `tests/csv.test.ts` ampliados; E2E `e2e/corte-dia.spec.ts` (cierre manual,
  pendientes y reapertura en escritorio y móvil). Tests de analítica/corte
  actualizados para usar el día operativo (robustos a cualquier hora Bogotá).

## [1.7.4] — 2026-12-07

Mantenimiento: cambio de contraseña propio y logo de la marca.

### Añadido
- `POST /v1/auth/change-password` (204): valida la contraseña actual (401 si no
  coincide), exige mínimo 8 caracteres (422) y actualiza el hash Argon2id.
  Spec-first en `specs/openapi.yaml` y `specs/PDR.yaml`; tipos regenerados.
- Diálogo *Cambiar contraseña* en el nav (escritorio y menú móvil) con
  confirmación y mensajes accesibles (`role="alert"`/`role="status"`).
- `frontend/public/logo.svg`: logo neón de la marca vectorizado con glow
  preservado, mostrado en la pantalla de login (`next/image`, `alt`). Trazado a
  resolución original, 16 colores y fuente suavizada (mejor fidelidad del glow
  que el primer intento a 10 colores), con marco redondeado oscuro en la UI.

### Corregido
- Un 401 de `change-password` ya no dispara el cierre de sesión global
  (interceptor de axios).

### Tests
- `backend/tests/test_change_password.py` (4 casos), E2E
  `change-password.spec.ts` y `logo.spec.ts`.

### Next.js 16
- `app/error.tsx` (error boundary global) y `app/not-found.tsx` (404 con
  enlace al tablero). Verificado: ruta inexistente responde 404 y renderiza.
- Revisión: los 11 `"use client"` son hojas interactivas reales (tablero WS,
  formularios, tabs, auth); el fetching va por React Query en paralelo, sin
  waterfalls que corregir.

### Backend
- Nuevo `app/services/users.py` con `get_by_email` (case-insensitive, opcional
  `exclude_id`) y `count_active_admins`; los usan el router de usuarios y el
  login. Se eliminan los helpers duplicados del router.
- `app/services/tables.py`: `has_orders(db, table_id)` encapsula la consulta que
  impide borrar una mesa con órdenes; el router DELETE la usa.
- Convención de nombres de constraints (`naming_convention` en `Base.metadata`):
  **no se aplicó**. Rompe la reproducción de migraciones antiguas (una migración
  posterior elimina un constraint con el nombre literal previo) y no se deben
  reescribir migraciones aplicadas; queda como mejora futura documentada.

### Playwright / CI
- `e2e/auth.setup.ts` + proyecto `setup`: inicia sesión una vez por rol
  (admin/mesero) y guarda `storageState`; los specs admin-only lo reutilizan
  (`test.use`) en vez de repetir el login (métricas usa el estado de mesero en su
  propio `describe`). `e2e/.auth/` queda en `.gitignore`.
- El test de WebSocket ya no usa `waitForTimeout(500)`: espera a que el socket
  abra (`addInitScript` + `waitForFunction`). Repetido 3× por proyecto sin flakes
  y más rápido (1.1 s vs 2.2 s).
- `playwright.config.ts`: `retries: CI ? 2 : 0` y reporte HTML en CI.
- CI: sube `playwright-report`/`test-results` como artifact siempre.
- Nuevo workflow programado `flaky.yml` (lunes 06:00 UTC) que corre
  `--fail-on-flaky-tests`: un test que solo pasa al reintentar rompe el job.

### Seguridad (M5)
- `gitleaks detect` sobre el historial completo (65 commits): **sin fugas**.
- `npm audit --omit=dev`: 0 vulnerabilidades; `pip-audit`: sin vulnerabilidades
  conocidas (solo se omite el propio paquete local).
- Los 4 commits de la rama cumplen Conventional Commits.
- `.pre-commit-config.yaml` opcional (ruff + ruff-format del backend, ESLint del
  frontend). Se activa con `pip install pre-commit && pre-commit install`.

## [1.7.3] — 2026-11-30 (en progreso)

Inicio del renombrado técnico completo de `posbar` a `blb` (prefijo de la marca).

### R0 — Spec-first
- Versión en `specs/PDR.yaml`, `specs/openapi.yaml`, `backend/app/main.py` y
  `frontend/package.json`: **1.7.3** (solo metadatos, sin cambios de forma).
- Tipos TS regenerados desde el contrato (diff estable).

### R1 — Identificadores técnicos
- Eventos y storage: `posbar:unauthorized` → `blb:unauthorized`,
  `posbar-theme` → `blb-theme`.
- IDs npm: `pos-bar-frontend` → `blb-frontend`, `pos-bar-backend` → `blb-backend`.
- `container_name`: `posbar-*` → `blb-*` en docker-compose.
- Backups: prefijo `blb-*.dump` y ruta `blb-backups` en scripts/docs.
- Se elimina el bloque Serveo del `Caddyfile` (ya no responde).
- CI, README y docs de despliegue apuntan a `blb`/`blb_*`.
- Correos de prueba en tests: `@posbar.com` → `@blb.com`.

### R2 — Base de datos renombrada
- `ALTER DATABASE pos_bar RENAME TO blb` en VPS y desarrollo local, con backup
  fresco y sin conexiones activas al momento del renombrado.
- `infra/.env` actualizado en la misma ventana (`POSTGRES_DB=blb`); el backend
  se recreó con el nuevo nombre y no se generó admin duplicado.
- Verificado en producción: 1 admin activo, catálogo 26 productos, OpenAPI 1.7.3,
  login 200, marca visible y WS mismo-origen 101 / origen ajeno 403.

### R3 — Servicio de túnel renombrado
- `cloudflared-posbar.service` → `cloudflared-blb.service` (Description:
  *Cloudflare Quick Tunnel para Bolirana Los Bros*), mismo `ExecStart`.
- Servicio viejo parado y deshabilitado; nuevo activo y habilitado.
- La URL del Quick Tunnel cambió a
  `https://told-star-gardening-smilies.trycloudflare.com` (verificada: login 200
  y marca visible). La anterior quedó fuera de servicio (530).

### R4a — P2.4 accesibilidad
- Target táctil mínimo global: botones, selects e inputs con `min-height/min-width: 44px`.
- Tokens de estado (`--free`, `--occupied`, `--paid`, `--closed`) oscurecidos y
  badges `danger/cancelled` con fondo destructivo sólido para cumplir contraste AA.
- `aria-label` en navegación (logo y links) para cumplir `link-name`.
- Nuevo `frontend/e2e/accessibility.spec.ts` con `@axe-core/playwright` sobre
  login, mesas, historial, corte y admin en desktop y mobile.
- `docs/AUDIT.md`: P2.3 (deuda `posbar`) y P2.4 (accesibilidad AAA/axe) marcados
  como corregidos; solo quedan P2.5 y P2.6.

### R4b — Verificación final y despliegue
- Desplegado en VPS: `git pull` + rebuild de frontend/caddy; todos los
  contenedores `blb-*` healthy, solo Caddy expone 80/443.
- Verificación fresca: 117 pytest, ruff/mypy OK, 49 Vitest, ESLint, build,
  47 E2E (3 skipped), `gen:types` sin diff, OpenAPI 1.7.3.
- VPS: 1 admin activo, catálogo 26 productos/precios correctos, login 200,
  WS ajeno 403 / mismo-origen 101, túnel `cloudflared-blb.service` activo.

Pendiente fuera de esta versión:
- P2.5: backup offsite cifrado y restore drill (requiere destino/credenciales).
- P2.6: filtrar eventos WS por rol/mesa si se añaden perfiles invitados.

## [1.7.2] — 2026-11-30

Endurecimiento de seguridad antes de exposicion publica.

### Seguridad
- Rate-limit: clave por `X-Real-IP` fijado por Caddy; ignora `X-Forwarded-For`
  falsificado. Tests con XFF aleatorio siguen dando 429.
- Sesion: `get_current_user` compara `payload["role"]` con `user.role`; un
  cambio de rol invalida tokens activos.
- CSV: neutraliza inyeccion de formulas (`= + - @ TAB CR`) con apostrofo.
- Caddy: anade CSP y fija `X-Real-IP` en todos los `reverse_proxy`.
- Infra: `docker-compose.prod.yml` elimina la publicacion de puertos de
  backend, frontend y db; solo Caddy expone 80/443.

### Tests
- Nuevos tests: `tests/test_rate_limit.py` (XFF spoofing),
  `tests/test_users.py` (rol invalida token), `frontend/tests/csv.test.ts`.

### Documentacion
- `docs/AUDIT.md`: actualizado a v1.7.2; P1.1/P1.2/P1.3 marcados como
  corregidos; sin P0/P1 abiertos.

## [1.7.1] — 2026-11-29 (en progreso)

Rebrand a **Bolirana Los Bros** (el nombre real del negocio) sin tocar identificadores técnicos.

### Cambiado
- Spec-first: `specs/PDR.yaml` (`meta.name`, `vision`) y `specs/openapi.yaml`
  (`info.title`, `info.description`, `version: 1.7.1`) adoptan la marca. El ejemplo de
  email del login pasa a `mesero@ejemplo.com` (los meseros no llevan la marca).
- `FastAPI(title="Bolirana Los Bros API", version="1.7.1")` y `frontend/package.json`
  en `1.7.1`. Tipos TS regenerados desde el contrato.
- Marca visible: nav (`nav.tsx`), login (`"Bolirana Los Bros — Ingreso"`, placeholder
  genérico), metadata (`layout.tsx`) y encabezados de README y `docs/*`.
- **No** se renombran contenedores, volúmenes de BD, el servicio de Cloudflared,
  `POSTGRES_DB`, los eventos `posbar:*` ni los IDs de npm: cambiarlos rompería el
  despliegue y los backups existentes. Queda documentado como deuda en la auditoría.

### Seguridad
- Credenciales seed: admin pasa a `admin@boliranalosbros.com` con hash de password
  intacto; mesero demo usa `mesero@ejemplo.com` (los meseros reales se crean
  después con correos personales, sin marca). Actualizados `backend/app/core/config.py`,
  `infra/.env.example`, `infra/docker-compose.yml`, `infra/smoke.sh`,
  `infra/load_catalog.py`, README, E2E y tests unitarios.
- WebSocket: validación del header `Origin` en `/ws/tables`; en producción se
  rechaza handshake sin Origin y solo se aceptan mismo-origen o la lista blanca
  `WS_ALLOWED_ORIGINS`. Configurable via variable de entorno.
- WebSocket: cierre de las conexiones activas de un usuario al hacer logout
  (`POST /v1/auth/logout`). El cliente recibe close `1008` y dispara
  `posbar:unauthorized` para volver al login.

### Tests
- Nuevos tests TDD en `backend/tests/test_ws.py`: rechazo por Origin no
  permitido, Origin configurado, Origin obligatorio en producción, logout cierra
  WS del usuario y no afecta a otros usuarios.

### Documentación
- `docs/AUDIT.md`: auditoría de seguridad, accesibilidad y datos v1.7.1 con
  hallazgos P0/P1/P2, evidencia OWASP/WCAG y estado de corrección. Sin P0
  abiertos; WS Origin y cierre al logout marcados como corregidos en esta
  versión; tres hallazgos P1 (XFF en rate-limit, rol del JWT obsoleto e
  inyección de fórmulas en CSV) quedan documentados como deuda priorizada.

## [1.7.0] — 2026-11-29

Gestión de mesas desde el tablero: el mesero crea, etiqueta, cierra y reutiliza.

### Agregado
- `POST /tables` y `PATCH /tables/{id}` abiertos al rol **mesero**: el tablero
  `/tables` es la herramienta diaria (crear mesa + etiqueta, cerrar, reutilizar
  número archivado). **`DELETE` sigue siendo exclusivo del admin.**
- `GET /tables?include_inactive=true` disponible también para el mesero, para que
  pueda ver y reutilizar mesas archivadas desde el propio tablero.
- Eventos WebSocket `table_created` y `table_archived`: otras sesiones actualizan
  el tablero sin recargar cuando alguien crea o cierra una mesa.
- Regla de idempotencia de archivado: cerrar dos veces no reescribe `archived_at`
  (el campo ya existía en `TableRead` desde v1.6).
- Sección `ux_ui.table_management_ux` en el PDR (Nielsen, WCAG 2.2 AA, HIG/Material
  de targets ≥ 44 px, regla de 3 toques, estados vacíos, foco visible) y
  `ux_ui.skills` con las skills de la fase UI.

### Cambiado
- Spec-first: `specs/PDR.yaml` a **1.7**, `specs/openapi.yaml` a **1.7.0** y
  tipos TS regenerados (solo comentarios de documentación, sin cambios de forma).
- `roles.waiter.crud` pasa a ser explícito por entidad: `tables: read_write`,
  `products`/`categories: read_only`.
- Historias: nuevas `HM-09` (gestionar mesas) y `HM-10` (archivadas + WS).
- `docs/OPERACION.md` y `docs/CLIENT_SPEC.md` alineados con el nuevo flujo.

### Verificado (Fase 0 — spec)
- `specs/PDR.yaml` y `specs/openapi.yaml` parsean; version `1.7` / `1.7.0`.
- `npm run gen:types` estable (mismo hash en 3 regen) y **0 líneas no-comentario**
  cambiadas en `lib/api-types.ts` → la forma del contrato no cambia.
- Suite sin regresión tras el bump: 104 tests backend, 29 frontend, 25 E2E
  (3 skipped), `ruff`, `mypy --strict`, `eslint`, `next build`.

### Verificado (Fase 1 — backend)
- 6 tests nuevos en `backend/tests/test_hardening_v17.py`: mesero crea/etiqueta/
  cierra/reutiliza mesas, 403 en `DELETE`, archivado idempotente, WS
  `table_created`/`table_archived` (incluido en pago total).
- Suite backend completa: **110 passed**, `ruff` limpio, `mypy --strict` sin
  errores.

### Verificado (Fase 2 — frontend)
- Tablero `/tables` reescrito: mesero (y admin) crean, etiquetan, cierran y
  reutilizan mesas sin entrar a Admin; pestañas Activas/Archivadas para ambos
  roles; dialogo único crear/reutilizar/editar con error 409 visible.
- Feedback optimista en crear/etiquetar/cerrar con rollback automático; la
  respuesta del servidor reemplaza la fila temporal al instante (evita actuar
  sobre un id inexistente).
- WebSocket con **coalescing** (una ráfaga → una invalidación), invalidación al
  reconectar y al volver la pestaña (`useRefreshOnVisible`).
- Vista Archivadas filtra localmente (`is_active`), ya que
  `include_inactive=true` devuelve activas + archivadas.
- Targets táctiles ≥ 44 px en los controles nuevos; español; foco visible.
- 19 tests unitarios nuevos (49 en total): hook WS (coalescing, backoff,
  reconexión, 1008), mutaciones optimistas (6 escenarios), diálogo (6) y
  `useRefreshOnVisible` (3).
- `eslint`, `vitest` (49), `next build`, E2E (25 passed / 3 skipped) y
  verificación manual con Playwright del flujo completo como mesero.

### Verificado (Fase 3 — cierre)
- `docs/ACEPTACION.md` incluye la sección 11 con 14 comprobaciones v1.7
  (mesero crea/etiqueta/cierra/reutiliza, permisos DELETE, WS, accesibilidad).
- `docs/DEPLOY.md` añade las comprobaciones de cierre del tablero v1.7.
- Suite E2E ampliada con `frontend/e2e/v17.spec.ts`: 6 tests × 2 proyectos
  (chromium + móvil): crear/etiquetar, cerrar/reutilizar, `Cerrar` deshabilitado
  en ocupadas, DELETE 403/204, targets ≥ 44 px y broadcast WS entre sesiones.
- Corrección de UX durante el cierre: `Cerrar mesa` se muestra **deshabilitado**
  (con título explicativo) en mesas ocupadas, en lugar de ocultarse, según la
  heurística de prevención de errores del PDR.
- Suite final: backend **110 passed** + `ruff`/`mypy --strict`; frontend
  **49 tests** + `eslint`/`next build`; E2E **37 passed / 3 skipped**
  (25 regresiones + 12 de v1.7).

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
