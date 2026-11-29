# Operación diaria — POS Bar v1.5.1

Guía rápida para el personal del bar. Para instalación y mantenedor, ver
[`DEPLOY.md`](./DEPLOY.md). Para la aceptación formal, ver
[`ACEPTACION.md`](./ACEPTACION.md).

## 1. Roles

| Rol        | Qué hace                                                                  |
| ---------- | ------------------------------------------------------------------------- |
| **Admin**  | Gestiona categorías, productos, stock, mesas y usuarios; ve el corte.     |
| **Mesero** | Abre mesas, agrega productos, cobra y ve el corte. No ve costos ni stock. |

> No compartas la cuenta de admin con los meseros. Cada persona debe tener su
> propio usuario. El sistema guarda quién registró o anuló cada pago.

## 2. Abrir y cerrar una mesa

1. En `/tables`, toca una mesa **Libre**.
2. **Abrir orden** → la mesa pasa a **Ocupada**.
3. Selecciona productos y cantidades; agrega notas si hace falta.
4. **Cerrar orden** cuando el cliente ya no pida más. La mesa sigue ocupada.
5. **Pagar total** o usa **Abonar** para cobrar por ítems/cantidades (pokers).
6. Cuando el saldo llega a 0, la orden queda `paid` y la mesa se libera sola.

Si un pago se registró por error, usa **Anular pago**. La orden vuelve a
`closed`/`partially_paid` y la mesa sigue ocupada. El registro queda en la
auditoría con usuario y fecha.

## 3. Inventario (v1.5)

- En **Admin → Productos**, cada producto tiene **Stock** y **Stock mínimo**.
  - Dejar **Stock vacío** = no se controla inventario para ese producto.
  - Si hay stock, se descuenta automáticamente al cobrar.
- Al anular un pago, el stock descontado se devuelve.
- Si no hay stock suficiente al cobrar, la app responde **409** con el mensaje
  `Stock insuficiente de <producto>` y **no descuenta nada**. Ajusta el stock
  desde Admin → Productos y vuelve a cobrar.
- La pestaña **Admin → Inventario** lista los productos con `stock <= min_stock`.
  El badge **bajo** también aparece en la tabla de productos.

## 4. Corte del día

1. Entrar a `/report` (admin o mesero).
2. Elegir la fecha (por defecto, hoy en `America/Bogota`).
3. Solo cuentan las órdenes `paid` con `paid_at` dentro de ese día.
4. **Exportar CSV** descarga `corte-YYYY-MM-DD.csv`, listo para Excel.

## 5. Usuarios (admin)

- **Admin → Usuarios** → _Agregar_: nombre, email, password y rol `waiter`.
- Para cambiar la clave de alguien: **Editar** → campo _Password_.
- Desactivar a un mesero no borra su historial; sus pagos siguen auditados.
- El admin no puede desactivarse ni quitarse el rol a sí mismo.

## 6. Si algo falla

| Síntoma                    | Acción                                                         |
| -------------------------- | -------------------------------------------------------------- |
| No carga la página         | Revisar la URL del túnel (`DEPLOY.md` §3.1) y `/health/ready`. |
| `401` al entrar            | La sesión expiró (24 h); inicia sesión de nuevo.               |
| `429` en login             | Demasiados intentos; espera un minuto.                         |
| Error `Stock insuficiente` | Ajustar stock en Admin → Productos y reintentar el cobro.      |
| La mesa no se actualiza    | Recargar; si persiste, revisar WebSocket (`DEPLOY.md` §12).    |
| Datos perdidos             | Restaurar el último backup (`DEPLOY.md` §9).                   |

## 7. Actualizar precios del catálogo (admin)

El catálogo real se carga o actualiza con `infra/load_catalog.py`. Es
**idempotente**: reejecutarlo no duplica productos; si un precio cambió, lo
actualiza.

Requisitos:

- Python 3.10+ (usa solo la librería estándar).
- Credenciales de un usuario admin.
- La URL pública del POS (Quick Tunnel o dominio propio).

Pasos:

1. Hacer backup antes de modificar:
   ```bash
   cd ~/app-bar/infra
   ./backup.sh
   ```
2. Exportar variables (nunca pegar el password en el repo):
   ```bash
   export POSBAR_URL="https://TU-URL.trycloudflare.com"
   export POSBAR_ADMIN_EMAIL="admin@tubar.com"
   export POSBAR_ADMIN_PASSWORD="tu-password"
   ```
3. Ejecutar:
   ```bash
   cd ~/app-bar
   python3 infra/load_catalog.py
   ```
4. Verificar:
   ```bash
   curl -fsS "$POSBAR_URL/health/ready"
   ```

Para cambiar un precio, edita el diccionario `CATALOG` dentro de
`infra/load_catalog.py` y vuelve a ejecutar. Para añadir control de stock
inicial, completa las columnas `stock` y `min_stock` del diccionario.

## 8. Cierre del día (checklist rápido)

- [ ] Todas las mesas con consumo están cobradas (`paid`).
- [ ] Corte revisado y CSV descargado.
- [ ] Productos con stock bajo repuestos o con alerta revisada.
- [ ] Backup diario ejecutado (`infra/backup.sh`).
