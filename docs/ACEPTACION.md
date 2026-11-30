# Checklist de aceptación — Bolirana Los Bros v1.7

Para firmar la entrega. Cada paso se ejecuta en el entorno final (VPS) con un
usuario admin y otro mesero. Marcar ✅ o ❌ y anotar observaciones.

## 1. Acceso y seguridad

| # | Prueba | Resultado esperado | ✅/❌ |
|---|---|---|---|
| 1.1 | Abrir `https://<dominio>` | Pantalla de login, sin advertencias de certificado | |
| 1.2 | Login con admin y con mesero | Redirige a `/tables`, menú según rol | |
| 1.3 | Cerrar sesión y volver a abrir `/tables` | Redirige a `/login` (cookie HttpOnly) | |
| 1.4 | Verificar `/health/ready` | `{"status":"ready"}` | |
| 1.5 | Intentar `http://<dominio>:8000` y `:5432` | Conexión rechazada (puertos no públicos) | |

## 2. Operación del mesero

| # | Prueba | Resultado esperado | ✅/❌ |
|---|---|---|---|
| 2.1 | Abrir una mesa libre | Mesa pasa a **Ocupada** y se crea orden `open` | |
| 2.2 | Agregar 2 productos con cantidades y nota | Subtotal correcto; nota visible | |
| 2.3 | Borrar la nota de un ítem | La nota desaparece (no reaparece al recargar) | |
| 2.4 | Cerrar la orden | Estado `closed`, mesa sigue ocupada | |
| 2.5 | Pagar 1 unidad de un ítem | `partially_paid`, mesa ocupada, "Pagado" parcial | |
| 2.6 | Anular ese abono | Vuelve a `closed`, queda registro de quién y cuándo | |
| 2.7 | Pagar total | Estado **Pagada**, mesa desaparece del tablero (archivada) | |
| 2.8 | Abrir otra sesión y ver la mesa cambiar sin recargar | Actualización en vivo por WebSocket | |
| 2.9 | Cancelar una orden sin pagos | Mesa libre, estado **Cancelada** | |
| 2.10 | Pagar con la misma `Idempotency-Key` dos veces | Un solo cobro, mismo comprobante | |

## 3. Administración

| # | Prueba | Resultado esperado | ✅/❌ |
|---|---|---|---|
| 3.1 | Crear/editar/desactivar categoría y producto | Cambios visibles para el mesero | |
| 3.2 | Crear mesa y usuario mesero | Aparecen en sus listados | |
| 3.3 | Resetear password de un mesero | El mesero entra con la nueva clave, no con la vieja | |
| 3.4 | Intentar desactivarse a sí mismo | 409 / error en la UI | |

## 4. Reportes

| # | Prueba | Resultado esperado | ✅/❌ |
|---|---|---|---|
| 4.1 | Abrir `/report` con fecha de hoy | Total, por mesa y por producto (solo órdenes pagadas) | |
| 4.2 | Exportar CSV | Descarga `corte-YYYY-MM-DD.csv`, abre en Excel con acentos | |
| 4.3 | Consultar `/orders` con otra fecha | Historial coherente con los pagos del día | |

## 5. Inventario (v1.5)

| # | Prueba | Resultado esperado | ✅/❌ |
|---|---|---|---|
| 5.1 | Admin crea producto con stock 5 y mínimo 2 | Se ve stock 5, sin badge "bajo" | |
| 5.2 | Mesero ve el mismo producto en el catálogo | No aparece stock, mínimo ni alerta | |
| 5.3 | Mesero cobra 2 unidades | Stock baja a 3 al recargar Admin → Productos | |
| 5.4 | Admin anula ese pago | Stock vuelve a 5 | |
| 5.5 | Producto con stock 1, se intenta cobrar 2 unidades | Error 409 "Stock insuficiente", stock sigue en 1 | |
| 5.6 | Bajar stock a 1 con mínimo 2 | Badge "bajo" y el producto aparece en Admin → Inventario | |
| 5.7 | Producto sin stock (campo vacío) | Se cobra normalmente, sigue sin control de stock | |

## 6. Operación

| # | Prueba | Resultado esperado | ✅/❌ |
|---|---|---|---|
| 6.1 | Ejecutar `infra/backup.sh` | Se crea `backups/posbar-<fecha>.dump` | |
| 6.2 | Ejecutar `infra/restore.sh <backup>` | Restaura tras confirmar; `/health/ready` en verde | |
| 6.3 | Reiniciar el servidor/VPS | Los contenedores arrancan solos, migraciones y seed idempotentes | |
| 6.4 | Revisar logs del stack | Sin 5xx y sin errores de WebSocket | |

## 7. UX/UI responsive y modo oscuro

| # | Prueba | Resultado esperado | ✅/❌ |
|---|---|---|---|
| 7.1 | Abrir en escritorio (≥1280 px) | Nav completo con texto; tablas y formularios visibles sin scroll horizontal | |
| 7.2 | Abrir en móvil (≤390 px) | Nav colapsa a drawer; tablas de Admin/Reportes permiten scroll horizontal | |
| 7.3 | Toogle de tema en escritorio | Alterna claro/oscuro y persiste tras recargar | |
| 7.4 | Toggle de tema en móvil | Dentro del drawer; alterna claro/oscuro y persiste tras recargar | |
| 7.5 | Orden abierta en móvil | Botones +/− y "Pagar total" miden ≥ 44 px y son clickeables sin `force` | |
| 7.6 | Modo oscuro en todas las vistas | Fondo, cards, badges, inputs y tablas se ven con contraste adecuado | |

## 8. Mesas archivadas (v1.6)

| # | Prueba | Resultado esperado | ✅/❌ |
|---|--------|--------------------|------|
| 8.1 | Pagar total en una mesa | La mesa desaparece del tablero de activas | |
| 8.2 | Admin → Mesas → Archivadas | La mesa aparece con badge **archivada** | |
| 8.3 | Crear otra mesa con el mismo número | Se crea (201), es otra fila, no tiene orden ni gasto | |
| 8.4 | Consultar el historial de la mesa original | Las órdenes y pagos siguen visibles y auditados | |
| 8.5 | Mesa libre activa → **Cerrar** en Admin | Pasa a archivadas; su número queda libre | |

## 9. Métricas en `/report` (v1.6)

| # | Prueba | Resultado esperado | ✅/❌ |
|---|--------|--------------------|------|
| 9.1 | Admin entra a `/report` → pestaña **Métricas** | KPIs y gráficas cargan en el rango por defecto | |
| 9.2 | Cambiar rango de fechas | Los KPIs y gráficas se actualizan | |
| 9.3 | Rango sin ventas (ej. mes futuro) | "Aún no hay ventas registradas" (no ceros engañosos) | |
| 9.4 | Botón **Ver tabla** | Muestra los mismos datos en tabla textual | |
| 9.5 | Admin con `cost = 0` en el catálogo actual | No aparece margen falso del 100 % | |
| 9.6 | Mesero entra a Métricas | Ve ventas y unidades; **no ve** costos ni márgenes | |
| 9.7 | Modo oscuro y móvil | Gráficas y tablas legibles, sin scroll horizontal de página | |

## 10. Idioma y accesibilidad (v1.6)

| # | Prueba | Resultado esperado | ✅/❌ |
|---|--------|--------------------|------|
| 10.1 | Badges de estado en órdenes y mesas | Textos en español: Abierta, Cerrada, Pago parcial, Pagada, Cancelada, Libre, Ocupada | |
| 10.2 | Login y Admin → Usuarios | Campo **Contraseña**, no "Password" | |
| 10.3 | Menú móvil y diálogos | **Menú**, **Cerrar** | |
| 10.4 | Navegación principal | **Mesas**, **Historial**, **Reportes**, **Admin** | |
| 10.5 | Foco con teclado en el tablero | Anillo visible al tabular por controles y tarjetas | |

## 11. Gestión de mesas desde `/tables` (v1.7)

| # | Prueba | Resultado esperado | ✅/❌ |
|---|--------|--------------------|------|
| 11.1 | Mesero entra a `/tables` | Ve **Nueva mesa** y las pestañas **Activas** / **Archivadas** (sin entrar a Admin) | |
| 11.2 | Mesero crea mesa con número y etiqueta | Aparece en Activas al instante con su etiqueta | |
| 11.3 | Mesero edita la etiqueta desde la tarjeta | El cambio se ve al instante y persiste al recargar | |
| 11.4 | Mesa libre → **Cerrar mesa** | Pasa a Archivadas sin pedir confirmación; su número queda libre | |
| 11.5 | Mesa ocupada | **Cerrar mesa** aparece deshabilitado con explicación | |
| 11.6 | Pestaña **Archivadas** | Muestra **solo** mesas archivadas (no las activas) | |
| 11.7 | **Reutilizar mesa N** en una archivada | El diálogo abre con el número prefijado; se crea otra mesa, sin etiqueta ni gasto heredado | |
| 11.8 | Crear dos veces el mismo número activo | Error 409 visible en español dentro del diálogo | |
| 11.9 | Cerrar dos veces la misma mesa | Segundo cierre no cambia la fecha de archivado (idempotente) | |
| 11.10 | `DELETE /tables/{id}` con mesero / con admin | 403 para mesero / 204 para admin | |
| 11.11 | Dos sesiones: crear y cerrar en la primera | La segunda ve la mesa aparecer y desaparecer sin recargar (WS `table_created` / `table_archived`) | |
| 11.12 | Botones nuevos del tablero en tablet/móvil | ≥ 44 × 44 px, foco visible y operables con teclado | |
| 11.13 | Crear y tocar **Editar** de inmediato | Edita la mesa real (no un id temporal): `PATCH` 200 | |
| 11.14 | Salir y volver a la pestaña del navegador | El tablero se refresca y no muestra datos fantasma | |

## Firma

| Rol | Nombre | Fecha | Firma |
|---|---|---|---|
| Cliente | | | |
| Desarrollo | | | |

**Observaciones:**
```text

```
