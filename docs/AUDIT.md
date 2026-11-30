# Auditoría de seguridad, accesibilidad y datos — Bolirana Los Bros v1.7.3

Fecha: 2026-11-30 · Commit auditado: `382b1b7` · Perímetro: repositorio
`app-bar` + despliegue VPS `APP-BAR` con stack `blb-*` y contrato
`specs/openapi.yaml` v1.7.3.

## Metodología

- Revisión estática de código (backend FastAPI, frontend Next.js, Caddy,
  Docker Compose, CI, scripts de operación).
- Ejecución de las suites completa (pytest, ruff, mypy, Vitest, ESLint,
  `next build`, Playwright E2E) contra contenedores reconstruidos.
- Comprobación visual con Chromium/Playwright sobre login y tablero.
- Referencias: **OWASP ASVS 4.0 / OWASP Top 10 2021**, **OWASP Password
  Storage Cheat Sheet**, **OWASP WebSocket Security Cheat Sheet**,
  **WCAG 2.2** (SC 1.3.1, 2.4.7, 2.4.11, 2.5.5, 2.5.8, 4.5.2).

## Veredicto

| Severidad | Abiertos | Corregidos en v1.7.2+ |
|---|---:|---:|
| **P0** (bloqueador) | 0 | 0 |
| **P1** (debe corregirse) | 0 | 3 |
| **P2** (higiene / mejora) | 2 | 5 |

No hay hallazgos **P0** ni **P1** abiertos. Los tres P1 (rate-limit por IP,
rol obsoleto del JWT e inyección de fórmulas en CSV) quedaron **corregidos y
cubiertos por tests**. En v1.7.3 se cerraron además P2.1, P2.2, P2.3 y P2.4;
quedan abiertos P2.5 (backup offsite/restore) y P2.6 (filtrado WS por rol si
algún día hay invitados). El contrato pasa a **1.7.3** sin cambios de forma.

---

## Resumen de hallazgos

| ID | Sev. | Ámbito | Hallazgo | Estado |
|---|---|---|---|---|
| P1.1 | P1 | Seguridad / API | La clave de rate-limit por IP se puede falsificar vía `X-Forwarded-For` | **Corregido** |
| P1.2 | P1 | Seguridad / sesión | El rol del JWT queda obsoleto hasta 24 h tras una degradación de rol | **Corregido** |
| P1.3 | P1 | Seguridad / datos | Inyección de fórmulas en el CSV del corte del día (CWE-1236) | **Corregido** |
| P2.1 | P2 | Seguridad / WS | Handshake WS sin validación de `Origin` | **Corregido** |
| P2.2 | P2 | Seguridad / WS | El logout no cerraba los WS activos del usuario | **Corregido** |
| P2.3 | P2 | Arquitectura | Identificadores técnicos siguen con la marca antigua (`posbar`) | **Corregido** (v1.7.3) |
| P2.4 | P2 | Accesibilidad | Targets táctiles AAA (44×44) no globales; sin auditoría automática axe | **Corregido** (v1.7.3) |
| P2.5 | P2 | Datos / operación | Backup solo local con retención de 7 días; sin copy offsite ni restore drill | Abierto |
| P2.6 | P2 | Seguridad / WS | Eventos WS difundidos a todos los usuarios autenticados (sin filtro por rol/mesa) | Abierto |

---

## 1. Seguridad

### 1.1 Controles verificados (evidencia)

| Control | Evidencia | Resultado |
|---|---|---|
| Password storage | `backend/app/core/security.py:22` usa `PasswordHash.recommended()` (Argon2id, parámetros OWASP: 19 MiB, 2 iteraciones, paralelismo 1). Ningún password en claro en BD ni en código. | OK |
| Cookie de sesión | `backend/app/api/v1/auth.py:31-41`: `HttpOnly`, `SameSite=Lax`, `Secure` en producción, `path=/`. | OK |
| JWT | `security.py:35-52`: HS256, `sub` + `role`, `iat`/`exp` (24 h). `sub` no contiene email. | OK |
| Autorización | `backend/app/api/deps.py:29-71`: `get_current_user` valida firma, UUID, `is_active`; `require_role` devuelve 403. Admin-only en categorías, productos (cost), usuarios, DELETE de mesa y reportes de costos. | OK |
| Costos ocultos al mesero | `services/analytics.py:5-8` y `api/v1/products.py:58-71`: `cost`/margen se serializan solo para admin. | OK |
| Idempotencia de pagos | `api/v1/orders.py:283-300,388-396`: `Idempotency-Key` por orden, mismo payment y respuesta en la misma transacción. | OK |
| Cancelación auditada | `models/payment.py:49-57` + `api/v1/payments.py:76`: soft-cancel con `cancelled_at`/`cancelled_by`; el pago no se borra ni suma al total cobrado. | OK |
| Headers HTTP | `infra/Caddyfile:17-24`: HSTS, CSP, `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `-Server`. | OK |
| Superficie de red | `infra/docker-compose.prod.yml`: backend/frontend/db sin puertos publicados; solo Caddy expone 80/443. | OK |
| Identificadores técnicos | v1.7.3: `blb-db/backend/frontend/caddy`, eventos `blb:*`, storage `blb-theme`, npm `blb-*`, BD `blb`. | OK |
| Accesibilidad AAA | E2E `accessibility.spec.ts` verifica targets ≥44 px + axe AA en 5 vistas; `@axe-core/playwright` en `package.json`. | OK |
| Rate-limit real | `core/rate_limit.py:26-62`: clave por `X-Real-IP` fijado por Caddy; ignora `X-Forwarded-For` falsificado; tests con XFF aleatorio. | OK |
| Rol JWT fresco | `api/deps.py:52-61`: compara `payload["role"]` con `user.role`; token obsoleto → 401. | OK |
| CSV seguro | `frontend/lib/csv.ts:4-18`: neutraliza `= + - @ TAB CR` con `'`. | OK |
| Secretos | `.gitignore:19-22` excluye `.env*`; `gitleaks` en CI (`.github/workflows/ci.yml:197-200`). Ningún password/JWT real versionado. | OK |
| Validación de producción | `core/config.py:74-96`: falla al arrancar si `JWT_SECRET` débil, `COOKIE_SECURE=False`, password admin de ejemplo o `SEED_DEMO_USERS=True`. | OK |
| Dependencias | CI ejecuta `pip-audit`, `npm audit --omit=dev`, `trivy` (vuln/secret/misconfig). | Configurado |
| Testing | 117 tests backend, 49 unitarios frontend, 47 E2E (3 skipped) · `ruff check`/`format`, `mypy --strict`, ESLint, `next build`. | OK |

### 1.2 Hallazgos corregidos en v1.7.2

#### P1.1 — Rate-limit por IP real (antes falsificable vía `X-Forwarded-For`)

- **Corrección**: `backend/app/core/rate_limit.py:26-62` ahora usa `X-Real-IP`
  fijado por Caddy (`header_up X-Real-IP {client_ip}` en `infra/Caddyfile`)
  y **ignora** `X-Forwarded-For`. Solo acepta `X-Real-IP` cuando el peer
  inmediato es una red privada/proxy de confianza.
- **Tests**: `tests/test_rate_limit.py:37` (`test_login_rate_limit_ignores_spoofed_xff`):
  rotar `X-Forwarded-For` no evade el bucket.
- **Estado**: **Corregido**.

#### P1.2 — Rol del JWT invalidado al cambiar

- **Corrección**: `api/deps.py:52-61` compara `payload["role"]` con
  `user.role`; si difieren, responde 401 y fuerza re-login.
- **Tests**: `tests/test_users.py:135`
  (`test_role_change_invalidates_existing_token`): promover un mesero invalida
  su token anterior.
- **Estado**: **Corregido**.

#### P1.3 — CSV sin inyección de fórmulas

- **Corrección**: `frontend/lib/csv.ts:4-18` antepone `'` a celdas que
  empiezan por `= + - @ TAB CR`.
- **Tests**: `frontend/tests/csv.test.ts` valida fórmulas neutralizadas y
  escaping de comillas.
- **Estado**: **Corregido**.

### 1.3 Hallazgos abiertos

Solo quedan P2 abiertos: **P2.5** (backup offsite cifrado y restore drill) y
**P2.6** (filtrar eventos WS por rol/mesa si se añaden invitados). P2.4
(accesibilidad AAA + axe) se cerró en v1.7.3 con tests E2E.

---

## 2. WebSocket (WS)

### 2.1 Correcciones aplicadas en v1.7.1

| ID | Hallazgo previo | Corrección | Evidencia |
|---|---|---|---|
| P2.1 | `/ws/tables` aceptaba cualquier `Origin`: un sitio malicioso podía abrir un socket con la cookie de la víctima (CSWSH). | `backend/app/api/ws.py:46-87`: exige `Origin` en producción; acepta mismo-origen, `WS_ALLOWED_ORIGINS` y localhost en dev; rechaza con close `1008`. | `backend/tests/test_ws.py:50,93` (`test_websocket_rejects_disallowed_origin`, `test_websocket_requires_origin_in_production`) y `test_websocket_allows_configured_origin`. |
| P2.2 | El logout borraba la cookie pero dejaba abiertos los WS, con eventos en vivo posteriores. | `core/websocket.py:33-72`: manager indexa conexiones por `user_id` y `close_user_connections()` cierra solo las del usuario que sale; `api/v1/auth.py:62-67` lo invoca en `POST /v1/auth/logout`. El cliente recibe `1008` y dispara `blb:unauthorized` (`hooks/use-tables-socket.ts:72-79`). | `backend/tests/test_ws.py:137` (`test_logout_closes_user_websocket`) y `:159` (`test_logout_does_not_close_other_user_websocket`). |

### 2.2 Observación abierta (P2.6)

Los eventos `order_event`/`table_event` (`services/orders.py:109-137`) se
difunden a **todas** las conexiones autenticadas. El payload incluye
`total_amount`, `amount_paid` y `remaining`, pero **no incluye `cost`**. Como
todos los usuarios son personal del bar, el riesgo es bajo; si en el futuro se
añaden roles invitados, hay que filtrar por rol/mesa. **Estado: Abierto**.

---

## 3. Accesibilidad

### 3.1 Controles verificados

- **Etiquetas y asociación**: `frontend/app/login/page.tsx:39,50` y
  `components/tables/table-form-dialog.tsx:82-108` usan `Label htmlFor` +
  `id`/`aria-label`.
- **Foco visible**: `components/ui/button.tsx:6` y `components/nav.tsx:71`
  incluyen `focus-visible:ring-2/3`.
- **Nombre accesible**: logo y links de navegación usan `aria-label`
  (`components/nav.tsx:112`, `components/nav.tsx:67`) para cumplir `link-name`.
- **Contraste AA/AAA**: tokens `--free/--occupied/--paid/--closed` oscurecidos
  y badges `danger/cancelled` con fondo sólido destructivo.
- **Estado semántico**: `aria-pressed` en el toggle de tema
  (`components/theme-toggle.tsx:26-27`) y en Activas/Archivadas
  (`app/(dash)/tables/page.tsx:191-200`); `role="alert"` para errores.
- **Alternativa textual de gráficas**: el toggle *Ver tabla*
  (`app/(dash)/report/metrics.tsx:120-125`) cumple el requisito de la PDR
  (`specs/PDR.yaml:645`) de no depender solo del color/gráfico.
- **Targets 44 px globales**: `app/globals.css` impone `min-height/min-width: 44px`
  a botones, selects e inputs; los iconos usan Button `size-icon` con esa base.
- **Auditoría automática**: `frontend/e2e/accessibility.spec.ts` ejecuta
  `@axe-core/playwright` y comprueba targets ≥44 px en login, mesas, historial,
  corte y admin.

### 3.2 P2.4 cerrado en v1.7.3

- **Corrección**: target mínimo global en `app/globals.css`, tokens de estado
  oscurecidos para contraste AA, badges destructivos sólidos y `aria-label` en
  navegación.
- **Tests**: `frontend/e2e/accessibility.spec.ts` pasa en proyectos `chromium`
  y `mobile` para las 5 vistas.
- **Estado**: **Corregido**.

### 3.3 Pendiente menor

- El target AAA está garantizado para botones/inputs/selects; links de
  navegación en escritorio siguen siendo compactos. No bloquea el uso y está
  cubierto por `axe` con `aria-label`.

---

## 4. Datos

- **Datos personales**: solo `users.name`, `users.email` y hash de password.
  No se almacenan documentos, teléfonos ni direcciones. El JWT usa `sub` (UUID),
  no email, por lo que cambiar el correo del admin no invalida sesiones
  abiertas (ver P1.2 para el rol).
- **Catálogo**: 26 productos / 3 categorías intactos tras la limpieza de datos
  de prueba del 2026-11-29 (MD5 `211cd037dc811d04940e1554c408b492`). No se
  ejecutó `infra/load_catalog.py` en producción porque sobrescribe precios.
- **Historial**: pagos y órdenes se conservan con soft-delete/soft-cancel
  (`cancelled_at`, `cancelled_by`, `archived_at`); no hay borrado físico de
  movimientos.
- **P2.5 — Backup**: `infra/backup.sh:21-34` genera dumps `pg_dump -Fc`, con
  retención local de 7 días y comentario explícito de copia externa manual.
  Existe un dump de seguridad (`posbar-2026-11-29-223541.dump`, MD5
  `f2ace88c7d26a0641ddf3cbf9e587917`) en VPS y copia local. Falta automatizar
  el envío cifrado offsite y un *restore drill* documentado. **Estado: Abierto**.

---

## 5. Contrato y versión

| Artefacto | Valor | Evidencia |
|---|---|---|
| `specs/PDR.yaml` | `meta.name: Bolirana Los Bros` | Parse YAML correcto. |
| `specs/openapi.yaml` | `info.title: Bolirana Los Bros API`, `version: 1.7.3` | Parse YAML correcto. |
| FastAPI | `title="Bolirana Los Bros API"`, `version="1.7.3"` | `app.openapi()["info"]` servido. |
| `frontend/package.json` | `1.7.3` | — |
| Tipos TS | 0 líneas no-comentario diferentes tras `npm run gen:types` | Hash estable en dos regeneraciones. |
| Forma del contrato | **Sin cambios** (solo `info` y un `@example` de email) | `git diff -U0 frontend/lib/api-types.ts`. |

### Deuda técnica D1 cerrada (P2.3)

En v1.7.3 se completó el renombrado técnico `posbar` → `blb` acordado con el
cliente: contenedores `blb-*`, BD `blb`, rutas/prefijos de backup, IDs npm,
eventos `blb:unauthorized`, storage `blb-theme` y servicio `cloudflared-blb`.
Se conservan dumps históricos con nombre `posbar-*` como respaldo.

---

## 6. Evidencia de verificación ejecutada

| Comando | Resultado |
|---|---|
| `pytest tests/ -x -q` | **117 passed** |
| `ruff check app/ tests/` + `ruff format --check` | All checks passed / 69 archivos formateados |
| `mypy app --strict` | Success: no issues found in 47 source files |
| `npm run lint` / `npm run test` / `npm run build` | ESLint limpio · 49 tests · build OK |
| `npx playwright test e2e/accessibility.spec.ts` | **10 passed** (5 vistas × desktop/mobile) |
| `npx playwright test` | **47 passed / 3 skipped** |
| `npm run gen:types` (×2) | Mismo hash · 0 líneas no-comentario en diff |
| `app.openapi()["info"]` | `Bolirana Los Bros API 1.7.3` |
| VPS | solo `blb-caddy` expone 80/443; 1 admin, 26 productos, login 200, WS 403/101 |

---

## 7. Priorización recomendada

1. **P2.5** — backup offsite cifrado y restore drill trimestral.
2. **P2.6** — filtrar eventos WS por rol/mesa si se añaden perfiles invitados.

**Conclusión**: la versión 1.7.3 cierra los hallazgos P0/P1 y también la deuda
de identificadores técnicos y accesibilidad AAA/axe. La app queda pública pero
con superficie reducida, rate-limit robusto, sesiones con rol fresco, CSV seguro
y pruebas E2E de accesibilidad.
