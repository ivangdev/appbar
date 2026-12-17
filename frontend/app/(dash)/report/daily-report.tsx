"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, Label } from "@/components/ui/input";
import { apiError, reportsApi } from "@/lib/api";
import { dailyReportToCsv, downloadCsv } from "@/lib/csv";
import {
  businessTodayBogota,
  canCloseBusinessDay,
  formatCOP,
} from "@/lib/utils";
import { useAuth } from "@/stores/auth";

const BOGOTA_TZ = "America/Bogota";

function fmtDateTime(iso?: string): string {
  if (!iso) return "";
  return new Intl.DateTimeFormat("es-CO", {
    timeZone: BOGOTA_TZ,
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(iso));
}

function fmtDayLabel(isoDate: string): string {
  return new Intl.DateTimeFormat("es-CO", {
    timeZone: BOGOTA_TZ,
    weekday: "long",
    day: "2-digit",
    month: "short",
  }).format(new Date(`${isoDate}T12:00:00Z`));
}

export default function DailyReportTab() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const queryClient = useQueryClient();
  const [date, setDate] = useState(businessTodayBogota());
  const [closeOpen, setCloseOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const { data, isLoading, isError } = useQuery({
    queryKey: ["report", date],
    queryFn: () => reportsApi.daily(date),
  });

  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ["report", date] });

  const closeDay = useMutation({
    mutationFn: () => reportsApi.closeBusinessDay(date),
    onSuccess: () => {
      setActionError(null);
      setCloseOpen(false);
      void invalidate();
    },
    onError: (e) => setActionError(apiError(e)),
  });
  const reopenDay = useMutation({
    mutationFn: () => reportsApi.reopenBusinessDay(date),
    onSuccess: () => {
      setActionError(null);
      void invalidate();
    },
    onError: (e) => setActionError(apiError(e)),
  });

  const isCurrent = date === businessTodayBogota();
  const pending = data?.pending_orders ?? [];
  const canClose = canCloseBusinessDay(data, isCurrent);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div>
          <h2 className="text-base font-semibold">Corte del dia</h2>
          {data && (
            <p className="text-sm text-muted-foreground">
              Dia operativo {fmtDayLabel(data.date)} · {fmtDateTime(data.period_start)}{" "}
              → {fmtDateTime(data.period_end)}
              {data.closed_at
                ? ` · cerrado manual ${fmtDateTime(data.closed_at)} por ${data.closed_by_name ?? ""}`
                : " · cierra automatico 06:00 si no se cierra a mano"}
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor="date">Fecha (dia operativo)</Label>
            <Input
              id="date"
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="w-44"
            />
          </div>
          {canClose && (
            <Button
              variant="outline"
              className="min-h-11"
              onClick={() => {
                setActionError(null);
                setCloseOpen(true);
              }}
            >
              Cerrar el dia
            </Button>
          )}
          {data?.closed_at && isAdmin && (
            <Button
              variant="outline"
              className="min-h-11"
              disabled={reopenDay.isPending}
              onClick={() => reopenDay.mutate()}
            >
              {reopenDay.isPending ? "Reabriendo..." : "Reabrir dia"}
            </Button>
          )}
          <Button
            variant="outline"
            disabled={!data}
            onClick={() =>
              data &&
              downloadCsv(`corte-${data.date}.csv`, dailyReportToCsv(data))
            }
          >
            <Download className="h-4 w-4" /> Exportar CSV
          </Button>
        </div>
      </div>

      {data && isCurrent && !data.closed_at && !canClose && (
        <p className="text-sm text-muted-foreground">
          Sin ventas registradas en este dia: se cerrara automatico a las 06:00
          cuando haya actividad, o podes cobrar una mesa para habilitar el
          cierre manual.
        </p>
      )}

      {actionError && (
        <p
          role="alert"
          className="rounded border border-destructive/20 bg-destructive/10 p-2 text-sm text-destructive"
        >
          {actionError}
        </p>
      )}

      {isLoading && (
        <p className="text-sm text-muted-foreground">Cargando...</p>
      )}

      {isError && (
        <p className="rounded border border-destructive/20 bg-destructive/10 p-2 text-sm text-destructive">
          No se pudo cargar el corte. Intenta de nuevo.
        </p>
      )}

      {data && (
        <>
          <Card>
            <CardHeader>
              <CardTitle>Total vendido</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-3xl font-bold tabular-nums">
                {formatCOP(data.total)}
              </p>
            </CardContent>
          </Card>

          {pending.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Mesas pendientes (no suman al corte)
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="flex flex-col gap-1 text-sm">
                  {pending.map((p) => (
                    <li key={p.table_number} className="flex justify-between gap-2">
                      <span>Mesa {p.table_number}</span>
                      <span className="font-medium tabular-nums">
                        {formatCOP(p.amount_due)}
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-xs text-muted-foreground">
                  Quedan abiertas: al pagarse cuentan en el dia del pago.
                </p>
              </CardContent>
            </Card>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Por mesa</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[12rem] text-sm">
                    <tbody>
                      {data.by_table.map((row) => (
                        <tr
                          key={row.table_number}
                          className="border-b border-border"
                        >
                          <td className="py-1.5">Mesa {row.table_number}</td>
                          <td className="py-1.5 text-right tabular-nums">
                            {formatCOP(row.total)}
                          </td>
                        </tr>
                      ))}
                      {data.by_table.length === 0 && (
                        <tr>
                          <td className="py-2 text-muted-foreground">
                            Sin ventas.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Por producto</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[16rem] text-sm">
                    <tbody>
                      {data.by_product.map((row) => (
                        <tr key={row.name} className="border-b border-border">
                          <td className="py-1.5">{row.name}</td>
                          <td className="py-1.5 text-center text-muted-foreground tabular-nums">
                            {row.qty}
                          </td>
                          <td className="py-1.5 text-right tabular-nums">
                            {formatCOP(row.revenue)}
                          </td>
                        </tr>
                      ))}
                      {data.by_product.length === 0 && (
                        <tr>
                          <td className="py-2 text-muted-foreground">
                            Sin ventas.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}

      <Dialog open={closeOpen} onOpenChange={setCloseOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Cerrar el dia operativo</DialogTitle>
            <DialogDescription>
              El corte del {fmtDayLabel(date)} queda cerrado en este instante.
              La madrugada ya vendida sigue siendo de esta noche; lo que se
              pague despues cuenta en la noche siguiente.
            </DialogDescription>
          </DialogHeader>

          {pending.length > 0 ? (
            <div className="flex flex-col gap-2">
              <p className="text-sm font-medium">
                Mesas pendientes (quedan abiertas, no suman a este corte):
              </p>
              <ul className="flex flex-col gap-1 text-sm">
                {pending.map((p) => (
                  <li key={p.table_number} className="flex justify-between gap-2">
                    <span>Mesa {p.table_number}</span>
                    <span className="tabular-nums">{formatCOP(p.amount_due)}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <p className="text-sm">No quedan mesas pendientes.</p>
          )}

          {actionError && (
            <p role="alert" className="text-sm text-destructive">
              {actionError}
            </p>
          )}

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setCloseOpen(false)}
            >
              Cancelar
            </Button>
            <Button
              type="button"
              disabled={closeDay.isPending}
              onClick={() => closeDay.mutate()}
            >
              {closeDay.isPending ? "Cerrando..." : "Cerrar el dia"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
