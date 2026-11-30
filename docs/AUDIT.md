# Auditoría de seguridad, accesibilidad y datos — Bolirana Los Bros v1.7.1

Fecha: 2026-11-29 · Commit auditado: `1db060e` · Perímetro: repositorio
`app-bar` + despliegue local docker-compose (stack `posbar-*`) + contrato
`specs/openapi.yaml` v1.7.1.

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

| Severidad | Abiertos | Corregidos en v1.7.1 |
|---|---:|---:|
| **P0** (bloqueador) | 0 | 0 |
| **P1** (debe corregirse) | 3 | 0 |
| **P2** (higiene / mejora) | 5 | 2 |

No hay hallazgos **P0** abiertos. Los dos hallazgos de bajo riesgo
identificados en el alcance acordado (validación de `Origin` en WebSocket y
cierre de conexiones al logout) quedaron **corregidos y cubiertos por tests** en
esta misma versión. El contrato pasa de 1.7.0 a **1.7.1** sin cambios de forma
(solo metadatos de marca/versión).

---

## Resumen de hallazgos

| ID | Sev. | Ámbito | Hallazgo | Estado |
|---|---|---|---|---|
| P1.1 | P1 | Seguridad / API | La clave de rate-limit por IP se puede falsificar vía `X-Forwarded-For` | Abierto |
| P1.2 | P1 | Seguridad / sesión | El rol del JWT queda obsoleto hasta 24 h tras una degradación de rol | Abierto |
| P1.3 | P1 | Seguridad / datos | Inyección de fórmulas en el CSV del corte del día (CWE-1236) | Abierto |
| P2.1 | P2 | Seguridad / WS | Handshake WS sin validación de `Origin` | **Corregido** |
| P2.2 | P2 | Seguridad / WS | El logout no cerraba los WS activos del usuario | **Corregido** |
| P2.3 | P2 | Arquitectura | Identificadores técnicos siguen con la marca antigua (`posbar`) | Aceptado (deuda D1) |
| P2.4 | P2 | Accesibilidad | Targets táctiles AAA (44×44) no globales; sin auditoría automática axe | Abierto |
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
| Headers HTTP | `infra/Caddyfile:17-24`: HSTS, `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `-Server`. | OK |
| Secretos | `.gitignore:19-22` excluye `.env*`; `gitleaks` en CI (`.github/workflows/ci.yml:197-200`). Ningún password/JWT real versionado. | OK |
| Validación de producción | `core/config.py:74-96`: falla al arrancar si `JWT_SECRET` débil, `COOKIE_SECURE=False`, password admin de ejemplo o `SEED_DEMO_USERS=True`. | OK |
| Dependencias | CI ejecuta `pip-audit`, `npm audit --omit=dev`, `trivy` (vuln/secret/misconfig). | Configurado |
| Testing | 115 tests backend, 49 unitarios frontend, 37 E2E (3 skipped) · `ruff check`/`format`, `mypy --strict`, ESLint, `next build`. | OK |

### 1.2 Hallazgos abiertos

#### P1.1 — Rate-limit por IP falsificable vía `X-Forwarded-For`

- **Evidencia**: `backend/app/core/rate_limit.py:5,26-29` usa `slowapi.util.get_remote_address`,
  que lee el **primer** valor de `X-Forwarded-For`. `infra/Caddyfile:29,53,71`
  y `frontend/next.config.ts:14-19` reenvían sin restringir cabeceras
  `Forwarded`; el propio comentario de `rate_limit.py` asume que la IP es
  confiable.
- **Impacto**: un atacante que envía `X-Forwarded-For: <IP aleatoria>` obtiene
  un bucket nuevo en cada intento y puede evadir el límite de
  `POST /v1/auth/token` (`AUTH_RATE_LIMIT`) → fuerza bruta de credenciales.
  OWASP ASVS 2.2.1 / Top 10 A07:2021.
- **Remediación**: configurar `trusted_proxies` en Caddy y derivar la IP del
  último hop de confianza (o usar `request.client.host` con el proxy
  correctamente saneado); añadir test con cabecera XFF suplantada. No se aplicó
  en v1.7.1 para no alterar el contrato ni la configuración de red sin
  validación en VPS.
- **Estado**: **Abierto**.

#### P1.2 — Rol del JWT obsoleto tras degradación

- **Evidencia**: `core/security.py:35-44` incluye `"role"` en el token con
  `exp = now + 24 h`. `api/deps.py:52-56` recarga el usuario y verifica
  `is_active`, pero **no compara** `payload["role"]` con `user.role`. La
  degradación de rol en `api/v1/users.py:117-118` tarda hasta 24 h en reflejarse
  en tokens ya emitidos (la desactivación sí es inmediata).
- **Impacto**: un administrador degradado a mesero conserva privilegios de
  admin hasta que expira su token. OWASP ASVS 3.2 / Session Management.
- **Remediación**: en `get_current_user`, rechazar o recalcular el rol cuando
  `payload.get("role") != user.role`; alternativamente incluir un `token_version`
  en el usuario o reducir `ACCESS_TOKEN_EXPIRE_HOURS`.
- **Estado**: **Abierto** (mitigado parcialmente: solo un admin puede degradar
  roles y la desactivación es inmediata).

#### P1.3 — Inyección de fórmulas en CSV

- **Evidencia**: `frontend/lib/csv.ts:4-7,23` escapa comillas, comas y saltos de
  línea, pero **no neutraliza** campos que empiezan por `=`, `+`, `-` o `@`.
  `dailyReportToCsv` incluye `row.name` (nombre de producto controlado por
  admin) y `table_number`. CWE-1236.
- **Impacto**: un nombre de producto con una fórmula se ejecuta al abrir el
  CSV en Excel/LibreOffice (fuga de datos del equipo del cajero). Requiere que
  un admin cree ese nombre y que alguien abra el archivo.
- **Remediación**: anteponer `'` a los campos que empiecen por `[=+\-@\t\r]` y
  añadir test unitario en `frontend/tests/csv.test.ts`.
- **Estado**: **Abierto**.

---

## 2. WebSocket (WS)

### 2.1 Correcciones aplicadas en v1.7.1

| ID | Hallazgo previo | Corrección | Evidencia |
|---|---|---|---|
| P2.1 | `/ws/tables` aceptaba cualquier `Origin`: un sitio malicioso podía abrir un socket con la cookie de la víctima (CSWSH). | `backend/app/api/ws.py:46-87`: exige `Origin` en producción; acepta mismo-origen, `WS_ALLOWED_ORIGINS` y localhost en dev; rechaza con close `1008`. | `backend/tests/test_ws.py:50,93` (`test_websocket_rejects_disallowed_origin`, `test_websocket_requires_origin_in_production`) y `test_websocket_allows_configured_origin`. |
| P2.2 | El logout borraba la cookie pero dejaba abiertos los WS, con eventos en vivo posteriores. | `core/websocket.py:33-72`: manager indexa conexiones por `user_id` y `close_user_connections()` cierra solo las del usuario que sale; `api/v1/auth.py:62-67` lo invoca en `POST /v1/auth/logout`. El cliente recibe `1008` y dispara `posbar:unauthorized` (`hooks/use-tables-socket.ts:72-79`). | `backend/tests/test_ws.py:137` (`test_logout_closes_user_websocket`) y `:159` (`test_logout_does_not_close_other_user_websocket`). |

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
- **Estado semántico**: `aria-pressed` en el toggle de tema
  (`components/theme-toggle.tsx:26-27`) y en Activas/Archivadas
  (`app/(dash)/tables/page.tsx:191-200`); `role="alert"` para errores.
- **Alternativa textual de gráficas**: el toggle *Ver tabla*
  (`app/(dash)/report/metrics.tsx:120-125`) cumple el requisito de la PDR
  (`specs/PDR.yaml:645`) de no depender solo del color/gráfico.
- **Targets nuevos**: E2E `frontend/e2e/v17.spec.ts:162` verifica ≥ 44 px en los
  controles del tablero v1.7 (WCAG 2.2 SC 2.5.5 AAA / HIG).

### 3.2 Hallazgo abierto (P2.4)

- **Evidencia**: `components/ui/input.tsx:11` usa `h-8` (32 px) y
  `components/ui/button.tsx` tamaños `sm` (28 px) en controles heredados;
  `docs/UX_AUDIT.md:61` ya documentó "tap targets casi todos < 44 px".
  `frontend/tests/` no incluye `axe`/`vitest-axe` y CI no ejecuta auditoría
  automática de accesibilidad.
- **Evaluación**: **WCAG 2.2 AA SC 2.5.8 (24×24)** sí se cumple en la mayoría de
  controles (28–32 px); **AAA SC 2.5.5 (44×44)** solo está garantizado en los
  controles nuevos del tablero. La PDR (`specs/PDR.yaml:666`) fija 44 px como
  objetivo de producto.
- **Remediación**: sublimar `h-11` en botones/Inputs de uso frecuente, añadir
  `axe-core` a Playwright y verificar contraste automatizado en dark mode.
- **Estado**: **Abierto**.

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
| `specs/openapi.yaml` | `info.title: Bolirana Los Bros API`, `version: 1.7.1` | Parse YAML correcto. |
| FastAPI | `title="Bolirana Los Bros API"`, `version="1.7.1"` | `app.openapi()["info"]` servido. |
| `frontend/package.json` | `1.7.1` | — |
| Tipos TS | 0 líneas no-comentario diferentes tras `npm run gen:types` | Hash estable en dos regeneraciones. |
| Forma del contrato | **Sin cambios** (solo `info` y un `@example` de email) | `git diff -U0 frontend/lib/api-types.ts`. |

### Deuda técnica aceptada (P2.3)

Por decisión D1 no se renombraron: contenedores `posbar-*`, volumen `db_data`,
`POSTGRES_DB=pos_bar`, servicio de Cloudflared, eventos `posbar:unauthorized` /
`posbar-theme` ni IDs de npm. Cambiarlos rompería despliegue y backups. Queda
registrado como deuda consciente, no como defecto funcional.

---

## 6. Evidencia de verificación ejecutada

| Comando | Resultado |
|---|---|
| `pytest tests/ -x -q` | **115 passed** |
| `ruff check app/ tests/` + `ruff format --check` | All checks passed / 69 archivos formateados |
| `mypy app --strict` | Success: no issues found in 47 source files |
| `npm run lint` / `npm run test` / `npm run build` | ESLint limpio · 49 tests · build OK |
| `npx playwright test` | **37 passed / 3 skipped** |
| `npm run gen:types` (×2) | Mismo hash · 0 líneas no-comentario en diff |
| `app.openapi()["info"]` | `Bolirana Los Bros API 1.7.1` |
| Playwright visual (contenedor reconstruido) | Login, metadata y nav muestran la marca |

---

## 7. Priorización recomendada

1. **P1.1** — fijar `trusted_proxies` en Caddy y sanear XFF antes de exponer el
   POS a Internet sin un WAF delante.
2. **P1.2** — validar el rol del JWT contra la BD en `get_current_user`.
3. **P1.3** — neutralizar fórmulas en `frontend/lib/csv.ts` + test.
4. **P2.5** — backup offsite cifrado y restore drill trimestral.
5. **P2.4** — targets 44 px globales + axe en CI.
6. **P2.6** — filtrar eventos WS por rol/mesa si se añaden perfiles invitados.

**Conclusión**: la versión 1.7.1 es apta para el uso previsto (POS interno de
la bolirana) y cierra los riesgos de WS incluidos en el alcance. Antes de una
exposición pública amplia o de incorporar usuarios externos, deben resolverse
los tres hallazgos P1.
