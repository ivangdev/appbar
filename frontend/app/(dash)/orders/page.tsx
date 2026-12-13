"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { ordersApi, productsApi, tablesApi } from "@/lib/api";
import { businessTodayBogota, formatCOP } from "@/lib/utils";
import { ORDER_STATUS_LABELS, orderStatusVariant, PAYMENT_METHOD_LABELS } from "@/lib/status";

export default function OrdersHistoryPage() {
  const [date, setDate] = useState(businessTodayBogota());
  const {
    data: orders = [],
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["orders-history", date],
    queryFn: () => ordersApi.history(date),
  });
  const { data: tables = [] } = useQuery({
    queryKey: ["tables"],
    queryFn: () => tablesApi.list(),
  });
  const { data: products = [] } = useQuery({
    queryKey: ["products"],
    queryFn: () => productsApi.list(),
  });

  const tableNumber = useMemo(() => {
    const map = new Map(tables.map((t) => [t.id, t.table_number]));
    return (id: string) => map.get(id) ?? "?";
  }, [tables]);

  const productName = useMemo(() => {
    const map = new Map(products.map((p) => [p.id, p.name]));
    return (id: string) => map.get(id) ?? "Producto";
  }, [products]);

  const total = orders.reduce((acc, order) => acc + order.total_amount, 0);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold">Historial de ordenes</h1>
          <p className="text-sm text-muted-foreground">
            {orders.length} ordenes · {formatCOP(total)} en consumo
          </p>
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="history-date">Fecha</Label>
          <Input
            id="history-date"
            type="date"
            value={date}
            className="w-44"
            onChange={(e) => setDate(e.target.value)}
          />
        </div>
      </div>

      {isLoading && (
        <p className="text-sm text-muted-foreground">Cargando...</p>
      )}
      {isError && (
        <p className="rounded border border-destructive/20 bg-destructive/10 p-2 text-sm text-destructive">
          No se pudo cargar el historial.
        </p>
      )}

      {!isLoading && orders.length === 0 && (
        <Card>
          <CardContent className="p-6 text-sm text-muted-foreground">
            No hay ordenes registradas para esa fecha.
          </CardContent>
        </Card>
      )}

      {orders.map((order) => (
        <Card key={order.id}>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>Mesa {tableNumber(order.table_id)}</CardTitle>
              <div className="flex items-center gap-3">
                <span className="text-sm text-muted-foreground">
                  Total {formatCOP(order.total_amount)} · Pagado{" "}
                  {formatCOP(order.amount_paid)}
                </span>
                <Badge variant={orderStatusVariant(order.status)}>
                  {ORDER_STATUS_LABELS[order.status]}
                </Badge>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <details className="group">
              <summary className="cursor-pointer text-sm text-muted-foreground hover:text-foreground">
                Ver detalle ({order.items.length} items ·{" "}
                {order.payments.length} pagos)
              </summary>
              <div className="mt-3 grid gap-4 md:grid-cols-2">
                <div>
                  <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground/70">
                    Consumo
                  </p>
                  <ul className="flex flex-col gap-1 text-sm">
                    {order.items.map((item) => (
                      <li key={item.id} className="flex justify-between gap-2">
                        <span>
                          {item.quantity} × {productName(item.product_id)}
                          {item.notes ? (
                            <span className="text-muted-foreground/60">
                              {" "}
                              · {item.notes}
                            </span>
                          ) : null}
                        </span>
                        <span className="text-muted-foreground">
                          {formatCOP(item.total_price)}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground/70">
                    Pagos
                  </p>
                  <ul className="flex flex-col gap-1 text-sm">
                    {order.payments.map((payment) => (
                      <li
                        key={payment.id}
                        className={
                          payment.cancelled_at
                            ? "text-muted-foreground/60 line-through"
                            : ""
                        }
                      >
                        {formatCOP(payment.amount)} ·{" "}
                        {PAYMENT_METHOD_LABELS[payment.method] ?? payment.method}
                        {payment.cancelled_at ? " · cancelado" : ""}
                      </li>
                    ))}
                    {order.payments.length === 0 && (
                      <li className="text-muted-foreground">Sin pagos.</li>
                    )}
                  </ul>
                </div>
              </div>
            </details>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
