# Auditoría de estrés, seguridad y UI — 2026-12-12

Alcance: **todo en local**, sin tocar la app desplegada. La BD operativa
`blb` no se escribió (313 órdenes antes y después); las pruebas corrieron
contra la BD aislada `blb_stress` con un backend aparte en `:8001`
(rate limit desactivado solo en esa instancia) y la suite contra
`blb_pytest`. Al cierre se detuvo `:8001` y se dropearon ambas BDs.

## Bugs corregidos en esta rama (pendientes de despliegue)

| Fix | Archivo | Evidencia |
|---|---|---|
| Reporte diario N+1 → agregación SQL | `backend/app/api/v1/reports.py` | 5,7 s → 4–25 ms |
| Pool 5+10 → 20+20 (QueuePool timeout) | `backend/app/core/db.py` | 50 VUs: 0 errores, p95 < 420 ms |
| Target táctiles 44 px en nav y «‹ Mesas» | `frontend/components/nav.tsx`, `tables/[id]/page.tsx` | Medido con Playwright: 32/20 px → 44 px |
| `setuptools>=78.1.1` (CVE-2025-47273 HIGH) | `backend/pyproject.toml` | trivy en imagen |
| `npm audit fix` (cross-spawn CRITICAL, minimatch) | `frontend/package-lock.json` | `npm audit`: 0 vulnerabilidades |

## Estrés (harness `scripts/stress/stress_harness.py`)

Flujo por VU: login, mesa, orden, 3 cervezas, subir/bajar cantidad, pago
parcial, pago total, lecturas. **`table_number` válido: 1–999 único entre
activas** (cada VU reutiliza el suyo; la mesa se archiva al pagar).

**Antes de los fixes** (pool 15, reporte N+1): 25 VUs en 0 errores pero
p50 ~150 ms y reporte diario p50 5,7 s; 100 VUs en colapso (login p50
30,5 s, 21×500 por `QueuePool limit of size 5 overflow 10 reached, connection
timed out` en el log).

**Después de los fixes:**

| Carga | Resultado |
|---|---|
| 50 VUs × 20 s | 391 órdenes, 4627 req, **0 errores**, p95 escrituras ≤ 420 ms, invariantes intactos |
| 100 VUs × 20 s | Degradado en la tormenta de login (p50 2,2 s, 13×500); resto OK |
| 200 VUs × 20 s | Colapso de login simultáneo; endpoints base siguen rápidos |

Pico de Postgres ~55 % CPU: **la BD nunca fue el cuello**. El límite es la
app: pool, verificación Argon2 sosteniendo la conexión en el login, y un
solo worker de uvicorn (el manager WebSocket es en memoria). Capacidad
cómoda: **~50 usuarios activos simultáneos**, muy por encima de un bar real
(<10 dispositivos). Invariantes verificados bajo carga: sin salto de orden,
sin sobrepagos, `paid_quantity ≤ quantity`.

## Volumen (`scripts/stress/volume_benchmark.py`, hasta 1M de órdenes)

| Órdenes | BD | Activa/mesa | Items | Diario | Analítica 30 d |
|---|---|---|---|---|---|
| 10.000 | 26 MB | 0,02 ms | 0,04 ms | ≤ 6 ms | 1,6 ms |
| 100.000 | 157 MB | 0,07 ms | 0,04 ms | ≤ 32 ms | 13 ms |
| 1.000.000 | 1.469 MB | 0,02 ms | 0,03 ms | ≤ 43 ms | 56 ms |

~1,5 KB por orden con índices. A 200 órdenes/día ≈ 110 MB/año: el disco
(401 GB libres) alcanza por décadas. Las consultas por rangos de fecha no
crecen con el histórico total, solo con la densidad del rango. El endpoint
`/orders/history` sin límite carga el grafo ORM completo del día: con días
de >10k órdenes (irreal en un bar) conviene paginarlo.

## Seguridad (`scripts/stress/security_probes.py` contra `:8001`)

Confirmado en vivo — **OK**: anónimos 401 en todo; mesero 403 en usuarios,
productos y borrado de mesas; rate limit de login activo (20 intentos →
429 medido en `:8002`); cookie HttpOnly/SameSite=Lax/Max-Age; sin fuga de
SQL ni stack traces; inyección → 422; Argon2id; JWT con chequeo de rol
vigente en HTTP; WS sin auth rechazado.

**Observados (pendientes, requieren cambio de contrato o diseño):**

| # | Hallazgo | Severidad |
|---|---|---|
| 1 | El login devuelve el JWT también en el cuerpo JSON (el frontend no lo usa) | Media |
| 2 | Cambiar la password no invalida sesiones previas (token viejo sigue válido) | Media |
| 3 | WS sin límite de conexiones por usuario (30 aceptadas) ni rate limit de handshake | Media |
| 4 | WS acepta el claim de rol obsoleto tras degradar/promover (HTTP sí fuerza re-login) | Baja |
| 5 | `logout` sin sesión responde 401 (no limpia la cookie) | Baja |
| 6 | Cualquier mesero opera órdenes de otro (diseño POS compartido; los pagos sí guardan `user_id`) | Info |
| 7 | CSP con `unsafe-inline`/`unsafe-eval` en `infra/Caddyfile` | Baja |
| 8 | Puerto 8000 publicado en el compose de dev: verificar que en prod no se exponga | Revisar |

Escáneres: `pip-audit` limpio · `gitleaks` limpio (68 commits) ·
`npm audit` 2 → **0 tras fix** · trivy: backend 60 HIGH de paquetes Debian
de la imagen base + setuptools (corregido el pin); frontend 34 HIGH + 1
CRITICAL en dependencias Node (lockfile actualizado; re-escanear tras
reconstruir imágenes en el despliegue).

## UI / visual (Playwright, solo lectura)

- 0 errores de consola en login, mesas, orden y reportes (desktop/móvil).
- Sin desborde horizontal en ninguna vista.
- Targets < 40 px medidos y corregidos (nav 32 px, «‹ Mesas» 20 px → 44 px).
- `/tables` renderiza **todas** las mesas sin paginación ni búsqueda: con
  198 activas en la BD de dev la página es enorme (en el bar, con ~10–30
  mesas, no molesta). Recomendado: buscador por número o paginación.
- Login, consumo/cierre y reportes se ven correctos en ambos temas.

## Verificación

- Backend: `pytest` **123 passed** (contra `blb_pytest`), `ruff check`
  limpio, `mypy --strict` limpio.
- Frontend: `eslint` limpio, `vitest` **49 passed**.
- E2E no ejecutado contra la app en uso (escribe datos); correr al cierre.

## Despliegue (cuando la app esté cerrada)

1. Backup (`infra/backup.sh`).
2. Reconstruir imágenes backend + frontend (incluye este fix, el de orden
   de items `c5bc59a`, y las actualizaciones de paquetes base).
3. `infra/smoke.sh` y prueba manual: 3 cervezas distintas, subir/bajar
   cantidad sin salto; reporte diario rápido; login.
4. Recién después: push y merge a `main`.
