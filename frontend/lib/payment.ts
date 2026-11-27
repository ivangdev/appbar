import type { OrderItem } from "@/lib/types";

type PayableItem = Pick<OrderItem, "quantity" | "paid_quantity" | "unit_price">;

/** Unidades pendientes de pagar de una linea (nunca negativo). */
export function pendingQuantity(item: PayableItem): number {
  return Math.max(0, item.quantity - item.paid_quantity);
}

/**
 * Cantidad que se abonara de una linea, acotada a 1..pendiente.
 * `requested` viene del input del usuario y puede ser invalido; en ese caso
 * se abona todo lo pendiente. Si no hay pendiente, devuelve 0.
 */
export function clampedPayQuantity(
  item: PayableItem,
  requested: number | undefined,
): number {
  const pending = pendingQuantity(item);
  if (pending <= 0) return 0;
  if (requested == null || Number.isNaN(requested)) return pending;
  return Math.min(Math.max(1, Math.trunc(requested)), pending);
}

/** Monto a abonar por esas unidades (pesos COP enteros). */
export function payAmount(item: PayableItem, quantity: number): number {
  return item.unit_price * Math.max(0, quantity);
}
