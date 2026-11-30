// Mapas centralizados de etiquetas en español para estados y metadatos.
// Fuente de verdad del PDR v1.6 (ux_ui.language).

import type { OrderStatus, TableStatus } from "@/lib/types";

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  open: "Abierta",
  closed: "Cerrada",
  partially_paid: "Pago parcial",
  paid: "Pagada",
  cancelled: "Cancelada",
};

export const TABLE_STATUS_LABELS: Record<TableStatus, string> = {
  free: "Libre",
  occupied: "Ocupada",
};

export const PAYMENT_METHOD_LABELS: Record<string, string> = {
  cash: "Efectivo",
  nequi: "Nequi",
  transfer: "Transferencia",
};

/** Devuelve la variante visual del Badge para cada estado de orden. */
export function orderStatusVariant(status: OrderStatus): string {
  switch (status) {
    case "open":
      return "open";
    case "closed":
      return "closed";
    case "partially_paid":
      return "partially_paid";
    case "paid":
      return "paid";
    case "cancelled":
      return "cancelled";
    default:
      return "default";
  }
}

/** Variante visual del Badge para estado de mesa. */
export function tableStatusVariant(status: TableStatus): string {
  return status === "occupied" ? "occupied" : "free";
}
