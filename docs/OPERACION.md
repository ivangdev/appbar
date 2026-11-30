# Operación diaria — Bolirana Los Bros v1.7

Guía rápida para el personal del bar. Para instalación y mantenedor, ver
[`DEPLOY.md`](./DEPLOY.md). Para la aceptación formal, ver
[`ACEPTACION.md`](./ACEPTACION.md).

## 1. Roles

| Rol        | Qué hace                                                                                          |
| ---------- | --------------------------------------------------------------------------------------------------- |
| **Admin**  | Todo lo del mesero + catálogo, stock, usuarios y **eliminar** mesas. Ve costos y márgenes.       |
| **Mesero** | Gestiona mesas desde `/tables` (crear, etiquetar, cerrar, reutilizar), cobra y ve el corte. No ve costos, stock ni puede eliminar mesas. |

> No compartas la cuenta de admin con los meseros. Cada persona debe tener su
> propio usuario. El sistema guarda quién registró o anuló cada pago.

## 2. Abrir y cerrar una mesa

1. En `/tables`, toca **Nueva mesa** si el puesto aún no está en el tablero:
   escribe el número y, si quieres, una etiqueta (ej. _Terraza 3_).
2. Toca una mesa **Libre**.
3. **Abrir orden** → la mesa pasa a **Ocupada**.
4. Selecciona productos y cantidades; agrega notas si hace falta.
5. **Cerrar orden** cuando el cliente ya no pida más. La mesa sigue ocupada.
6. **Pagar total** o usa **Abonar** para cobrar por ítems/cantidades (pokers).
7. Cuando el saldo llega a 0, la orden queda `paid` y la mesa **se archiva sola**
   (pasa a "Archivadas" y desaparece del tablero de mesas activas).

Si un pago se registró por error, usa **Anular pago**. La orden vuelve a
`closed`/`partially_paid` y la mesa sigue ocupada. El registro queda en la
auditoría con usuario y fecha.

> Si reenvías un cobro por un problema de red, usa la misma **Idempotency-Key**
> para no cobrar dos veces. El sistema devuelve el pago original.

## 3. Mesas archivadas (v1.6, gestión ampliada en v1.7)

- Al pagar el total, la mesa se archiva y su número queda libre.
- En `/tables` puedes alternar entre **Activas** y **Archivadas** (admin y mesero).
- Una mesa **libre** activa puede cerrarse manualmente con **Cerrar** en su
  tarjeta. No se pide confirmación: no se pierde información.
- Para reabrir el mismo número, usa **Reutilizar mesa N** en la vista
  Archivadas (o créala de nuevo en la barra **Nueva mesa**). La mesa nueva es
  otra fila: no hereda consumos ni gastos del historial.
- Las órdenes antiguas siguen consultables en **Historial** y en los cortes.
- **Eliminar** una mesa (borrado definitivo) es solo del admin y solo si nunca
  tuvo órdenes; para cerrar mesas con historia existe **Cerrar**.

## 4. Inventario (v1.5)

- En **Admin → Productos**, cada producto tiene **Stock** y **Stock mínimo**.
  - Dejar **Stock vacío** = no se controla inventario para ese producto.
  - Si hay stock, se descuenta automáticamente al cobrar.
- Al anular un pago, el stock descontado se devuelve.
- Si no hay stock suficiente al cobrar, la app responde **409** con el mensaje
  `Stock insuficiente de <producto>` y **no descuenta nada**. Ajusta el stock
  desde Admin → Productos y vuelve a cobrar.
- La pestaña **Admin → Inventario** lista los productos con `stock <= min_stock`.
  El badge **bajo** también aparece en la tabla de productos.

## 5. Reportes y métricas (v1.6)

En `/report` hay dos pestañas:

- **Corte**: el corte operativo de siempre (total, por mesa, por producto, CSV).
- **Métricas**: rango de fechas, KPIs y gráficas de ventas por día, categoría,
  producto y mesa. El botón **Ver tabla** muestra los datos en formato textual.

Reglas de las Métricas:

- Las ventas son netas de órdenes `paid` en el rango (`America/Bogota`).
- El mesero ve solo ventas y unidades; **no ve costos ni márgenes**.
- Los márgenes aparecen solo para admin **y solo si hay costos reales cargados**.
  Como los precios del catálogo son de venta y `cost = 0`, hoy se muestran como
  no disponibles en vez de un 100 % engañoso (ver §8).
- Si no hay ventas en el rango, se muestra "Aún no hay ventas registradas".

## 6. Usuarios (admin)

- **Admin → Usuarios** → _Agregar_: nombre, email, contraseña y rol `waiter`.
- Para cambiar la clave de alguien: **Editar** → campo _Contraseña_.
- Desactivar a un mesero no borra su historial; sus pagos siguen auditados.
- El admin no puede desactivarse ni quitarse el rol a sí mismo.

## 7. Si algo falla

| Síntoma                    | Acción                                                         |
| -------------------------- | -------------------------------------------------------------- |
| No carga la página         | Revisar la URL del túnel (`DEPLOY.md` §3.1) y `/health/ready`. |
| `401` al entrar            | La sesión expiró (24 h); inicia sesión de nuevo.               |
| `429` en login             | Demasiados intentos; espera un minuto.                         |
| Error `Stock insuficiente` | Ajustar stock en Admin → Productos y reintentar el cobro.      |
| La mesa no se actualiza    | Recargar; si persiste, revisar WebSocket (`DEPLOY.md` §12).    |
| Datos perdidos             | Restaurar el último backup (`DEPLOY.md` §9).                   |

## 8. Costos y actualización del catálogo (admin)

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

**Costos:** los valores de la lista entregada son precios de venta, no costos de
compra. Por eso `cost = 0` y las Métricas no muestran márgenes. Cuando se
consigan los costos reales, se cargan en la columna `cost` de `CATALOG` y se
reejecuta el script; los márgenes aparecen automáticamente sin tocar el código.

## 9. Cierre del día (checklist rápido)

- [ ] Todas las mesas con consumo están cobradas (`paid`).
- [ ] Corte revisado y CSV descargado.
- [ ] Productos con stock bajo repuestos o con alerta revisada.
- [ ] Backup diario ejecutado (`infra/backup.sh`).
