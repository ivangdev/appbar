"use client";

import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { reportsApi } from "@/lib/api";
import { dailyReportToCsv, downloadCsv } from "@/lib/csv";
import { formatCOP, todayBogota } from "@/lib/utils";

export default function DailyReportTab() {
  const [date, setDate] = useState(todayBogota());
  const { data, isLoading, isError } = useQuery({
    queryKey: ["report", date],
    queryFn: () => reportsApi.daily(date),
  });

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <h2 className="text-base font-semibold">Corte del dia</h2>
        <div className="flex items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor="date">Fecha</Label>
            <Input
              id="date"
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="w-44"
            />
          </div>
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
    </div>
  );
}
