# Pasos pendientes (manuales) — v1.6

Este documento es la **checklist para ejecutar ahora, paso a paso**. Marca ✅ a
medida que avances. Todo lo que está aquí requiere acceso al VPS o credenciales
reales; el repo ya está listo y verificado (ver `CHANGELOG.md`).

> Convención: ejecuta los comandos **en el VPS**, salvo que se indique lo
> contrario. Sustituye `<...>` por tus valores reales. Nunca pegues secretos en
> el chat ni los versiones en git.

---

## Paso 1 — Preparar acceso

- [ ] Conectar la **VPN** y verificar acceso al VPS.

```bash
ssh <usuario>@192.168.80.17
```

- [ ] Ubicar el repo (si no existe, clonarlo desde `https://github.com/ivangdev/appbar.git`).

```bash
cd ~/app-bar      # ruta real del repo en el VPS
git status
```

> `git status` debe estar limpio. Si hay cambios locales, revisarlos antes de
> continuar (no descartes nada sin entenderlo).

---

## Paso 2 — Traer la versión v1.6

- [ ] **Hacer backup antes de tocar producción** (regla obligatoria).
- [ ] Traer los commits de hardening, mesas archivadas, métricas y docs.

```bash
cd ~/app-bar/infra && ./backup.sh
cd ~/app-bar && git pull origin main
git log --oneline -12
```

Debes ver, entre otros:

```
<hash> docs: cierre v1.6 — operación, aceptación y pasos pendientes
5eddb4e feat: F5 UI español, mesas archivadas y métricas en /report
<hash> feat: F4 analítica backend ...
<hash> feat: F3 mesas archivadas ...
<hash> feat: F2 hardening backend ...
<hash> feat: F1 spec y contrato v1.6 ...
6237f68 feat(ui): migracion completa a tokens semanticos y modo oscuro (U5)
```

> El catálogo real (26 productos / 3 categorías) **ya está cargado** en
> producción; no hace falta recargarlo salvo que cambien precios o lleguen costos.

---

## Paso 3 — Revisar secretos ANTES de reconstruir

- [ ] Abrir y revisar `infra/.env` (nunca versionarlo).

```bash
cd ~/app-bar/infra
chmod 600 .env
grep -E '^(APP_ENV|COOKIE_SECURE|SEED_DEMO_USERS|INITIAL_ADMIN_EMAIL|DOMAIN)=' .env
```

Valores esperados en producción:

| Variable | Valor |
|---|---|
| `APP_ENV` | `production` |
| `COOKIE_SECURE` | `True` (el túnel da HTTPS) |
| `SEED_DEMO_USERS` | `False` |
| `INITIAL_ADMIN_EMAIL` | correo real del admin |
| `INITIAL_ADMIN_PASSWORD` | password fuerte, **distinta** de `admin12345` |
| `JWT_SECRET` | aleatorio, ≥ 48 caracteres |
| `POSTGRES_PASSWORD` | aleatoria |
| `NEXT_PUBLIC_API_URL` | vacío |

- [ ] Si `INITIAL_ADMIN_PASSWORD` sigue siendo la de ejemplo, cámbiala ahora en `.env`.

```bash
openssl rand -base64 24     # para generar una password
```

- [ ] Si cambiaste `JWT_SECRET` o `POSTGRES_PASSWORD`, ten presente que:

  - `JWT_SECRET`: invalida todas las sesiones (pedir login de nuevo).
  - `POSTGRES_PASSWORD`: debe coincidir con la BD y el backend, y requiere reinicio.

---

## Paso 4 — Reconstruir y arrancar el stack

- [ ] Reconstruir backend y frontend (esto aplica la migración de stock sola).

```bash
cd ~/app-bar/infra
docker compose -f docker-compose.yml -f docker-compose.prod.yml \
  --profile proxy up -d --build
```

- [ ] Esperar a que esté healthy.

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
curl -fsS http://localhost/health/ready          # {"status":"ready"} (vía Caddy)
curl -fsS http://localhost/login > /dev/null && echo "frontend OK"
```

- [ ] Confirmar que la migración v1.6 quedó aplicada.

```bash
docker compose exec backend alembic current
# debe mostrar: f838242d6314 (head)
```

> Si sale `Can't locate revision identified by 'f838242d6314'`, es que la imagen
> del backend es antigua: repetir el `up -d --build` del paso 4.

---

## Paso 5 — Verificar la URL pública

- [ ] Obtener la URL del Quick Tunnel vigente.

```bash
journalctl --user -u cloudflared-posbar.service --no-pager -n 80 \
  | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1
```

- [ ] Probar desde el VPS y desde el celular con **datos móviles** (sin VPN).

```bash
URL="<pegar-aquí-la-URL>"
curl -fsS "$URL/health/ready"      # {"status":"ready"}
```

- [ ] Compartir la URL con el cliente y avisar de que puede cambiar si el túnel se reinicia.

> Cuando el cliente tenga dominio, migrar a **túnel nombrado** siguiendo
> `docs/DEPLOY.md` §3.2. No hay que abrir puertos ni reconstruir el frontend.

---

## Paso 6 — Dejar las credenciales listas (5 personas máx.)

Regla: **una cuenta por persona**, admin separado de meseros. No compartir claves.

- [ ] Entrar con el admin inicial y cambiar su password si aún es la de ejemplo:
      **Admin → Usuarios → Editar → Password**.
- [ ] Crear hasta 4 meseros reales: **Admin → Usuarios → Agregar**
      (nombre, email, password, rol `waiter`).
- [ ] Desactivar los usuarios demo (`mesero@posbar.com`) si `SEED_DEMO_USERS` estuvo en `True`.
- [ ] Confirmar que el admin no se ha desactivado ni degradado a sí mismo.

Detalle en `docs/OPERACION.md` §5.

---

## Paso 7 — Smoke autenticado (v1.6)

Ejecutar con el **admin real** y verificar:

- [ ] Login y `/health/ready` en verde; textos en español (`Contraseña`, `Menú`).
- [ ] Admin → Productos: crear producto con `Stock = 5` y `Stock mínimo = 2`.
- [ ] Mesero: abrir mesa, agregar 2 unidades, pagar total.
- [ ] La mesa pagada desaparece del tablero y aparece en **Archivadas**.
- [ ] Admin → Mesas: crear otra con el mismo número; no tiene orden ni gasto.
- [ ] Admin → Productos: el stock debe bajar de **5 a 3**.
- [ ] Mesero: anular ese pago; el stock debe volver a **5**.
- [ ] Producto con stock 1: intentar cobrar 2 → error **409 "Stock insuficiente"** y stock sigue en 1.
- [ ] Bajar stock a 1 con mínimo 2 → badge **bajo** y aparece en **Admin → Inventario**.
- [ ] `/report` → pestaña **Corte**: total correcto y **Exportar CSV** descarga el archivo.
- [ ] `/report` → pestaña **Métricas**: KPIs y gráficas; en rango sin ventas, estado vacío.
- [ ] Con mesero: Métricas no muestra costos ni márgenes.
- [ ] Segunda sesión: la mesa cambia en vivo por WebSocket.

> Este smoke es el pendiente que necesita password real. Los casos exactos están
> en `docs/ACEPTACION.md` §§5, 8, 9 y 10. Opcionalmente verificar el toggle de
> tema y la navegación móvil (`ACEPTACION.md` §7).

---

## Paso 8 — Aceptación formal del cliente

- [ ] Abrir `docs/ACEPTACION.md`.
- [ ] Ejecutar admin y mesero **todas** las secciones (1 a 10).
- [ ] Marcar ✅/❌ y anotar observaciones.
- [ ] Firmar la tabla final con fecha (Cliente + Desarrollo).

---

## Paso 9 — Backups

- [ ] Verificar que el cron de backups sigue activo.

```bash
crontab -l | grep posbar
```

- [ ] Ejecutar un backup manual y probar el restore en BD temporal.

```bash
cd ~/app-bar/infra
./backup.sh
# probar restore según docs/DEPLOY.md §9 (en BD temporal, nunca en producción directo)
```

- [ ] Copiar al menos un backup **fuera del VPS** (S3/Backblaze/otro host).

---

## Paso 10 — Cierre

- [ ] Revisar `docs/DEPLOY.md` §11 (checklist de producción) completo.
- [ ] Revisar `docs/OPERACION.md` §9 (cierre del día) y §5 (métricas) con el personal.
- [ ] Confirmar que no hay puertos 5432/8000/3000 expuestos en la WAN.
- [ ] Logs sin 5xx ni errores de WebSocket:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs --tail=200
```

- [ ] Comunicar al cliente: URL, credenciales por canal seguro y runbook.

---

## Si algo falla

| Síntoma | Ir a |
|---|---|
| Backend no arranca por migración | Paso 4 (rebuild) y `DEPLOY.md` §5 |
| No carga la URL pública | Paso 5 y `DEPLOY.md` §3.1 |
| Error `Stock insuficiente` | `OPERACION.md` §4 / `ACEPTACION.md` §5 |
| Login 401/429 | `OPERACION.md` §7 |
| Mesa no aparece al pagar | `OPERACION.md` §3 / `ACEPTACION.md` §8 |
| Métricas sin márgenes | `OPERACION.md` §8 (costos) / `ACEPTACION.md` §9 |
| Pérdida de datos | `DEPLOY.md` §9 (restore) |

---

**Estado:** repo en v1.6 verificado; queda únicamente esta ejecución manual en el VPS.
