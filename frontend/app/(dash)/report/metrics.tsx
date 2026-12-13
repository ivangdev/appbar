"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { reportsApi } from "@/lib/api";
import { businessTodayBogota, formatCOP } from "@/lib/utils";
import { useAuth } from "@/stores/auth";

const COLORS = [
  "var(--color-primary)",
  "var(--color-free)",
  "var(--color-occupied)",
  "var(--color-paid)",
  "var(--color-closed)",
  "var(--color-destructive)",
];

function startOfMonth(): string {
  const today = businessTodayBogota();
  return today.slice(0, 8) + "01";
}

export default function MetricsTab() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [from, setFrom] = useState(startOfMonth());
  const [to, setTo] = useState(businessTodayBogota());
  const [showTable, setShowTable] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["analytics", from, to],
    queryFn: () => reportsApi.analytics(from, to),
  });

  if (isLoading) {
    return <p className="text-sm text-muted-foreground">Cargando metricas...</p>;
  }
  if (isError || !data) {
    return (
      <p className="rounded border border-destructive/20 bg-destructive/10 p-2 text-sm text-destructive">
        No se pudieron cargar las metricas.
      </p>
    );
  }

  const { summary } = data;
  const empty = summary.paid_orders === 0;

  const kpi = [
    { label: "Ventas netas", value: formatCOP(summary.net_sales) },
    { label: "Ordenes pagadas", value: String(summary.paid_orders) },
    { label: "Ticket promedio", value: formatCOP(summary.average_ticket) },
    { label: "Unidades vendidas", value: String(summary.units_sold) },
  ];

  if (isAdmin && summary.has_costs) {
    kpi.push(
      {
        label: "Margen bruto",
        value: formatCOP(summary.gross_profit ?? 0),
      },
      {
        label: "% margen",
        value: `${summary.gross_margin_pct ?? 0}%`,
      },
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div className="flex flex-col gap-1">
          <h2 className="text-base font-semibold">Metricas de ventas</h2>
          <p className="text-sm text-muted-foreground">
            {data.from_date} a {data.to_date}
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor="metrics-from">Desde</Label>
            <Input
              id="metrics-from"
              type="date"
              value={from}
              onChange={(e) => setFrom(e.target.value)}
              className="w-40"
            />
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="metrics-to">Hasta</Label>
            <Input
              id="metrics-to"
              type="date"
              value={to}
              onChange={(e) => setTo(e.target.value)}
              className="w-40"
            />
          </div>
          <Button variant="outline" onClick={() => void refetch()}>
            Actualizar
          </Button>
          <Button
            variant="outline"
            onClick={() => setShowTable((s) => !s)}
          >
            {showTable ? "Ver graficas" : "Ver tabla"}
          </Button>
        </div>
      </div>

      {empty ? (
        <Card>
          <CardContent className="p-6 text-sm text-muted-foreground">
            Aun no hay ventas registradas en este rango.
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
            {kpi.map((item) => (
              <Card key={item.label}>
                <CardContent className="p-4">
                  <p className="text-xs text-muted-foreground">{item.label}</p>
                  <p className="mt-1 text-xl font-semibold tabular-nums">
                    {item.value}
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Ventas por dia">
              {showTable ? (
                <SimpleTable
                  headers={["Fecha", "Ventas", "Ordenes"]}
                  rows={data.by_day.map((d) => [
                    d.date,
                    formatCOP(d.net_sales),
                    String(d.paid_orders),
                  ])}
                />
              ) : (
                <ResponsiveContainer width="100%" height={250}>
                  <LineChart data={data.by_day}>
                    <CartesianGrid stroke="var(--color-border)" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                      axisLine={{ stroke: "var(--color-border)" }}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `$${Number(v) / 1000}k`}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "var(--color-card)",
                        border: "1px solid var(--color-border)",
                        borderRadius: "var(--radius-md)",
                        color: "var(--color-card-foreground)",
                      }}
                      formatter={(value) => formatCOP(Number(value))}
                    />
                    <Line
                      type="monotone"
                      dataKey="net_sales"
                      name="Ventas"
                      stroke="var(--color-primary)"
                      strokeWidth={2}
                      dot={{ r: 3, fill: "var(--color-primary)" }}
                      activeDot={{ r: 5 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard title="Ventas por categoria">
              {showTable ? (
                <SimpleTable
                  headers={["Categoria", "Unidades", "Ventas"]}
                  rows={data.by_category.map((c) => [
                    c.name,
                    String(c.units),
                    formatCOP(c.revenue),
                  ])}
                />
              ) : (
                <ResponsiveContainer width="100%" height={250}>
                  <PieChart>
                    <Pie
                      data={data.by_category}
                      dataKey="revenue"
                      nameKey="name"
                      innerRadius={60}
                      outerRadius={90}
                      paddingAngle={2}
                    >
                      {data.by_category.map((_, i) => (
                        <Cell key={`cell-${i}`} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        background: "var(--color-card)",
                        border: "1px solid var(--color-border)",
                        borderRadius: "var(--radius-md)",
                        color: "var(--color-card-foreground)",
                      }}
                      formatter={(value) => formatCOP(Number(value))}
                    />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard title="Top productos">
              {showTable ? (
                <SimpleTable
                  headers={["Producto", "Unidades", "Ventas"]}
                  rows={data.by_product.slice(0, 10).map((p) => [
                    p.name,
                    String(p.units),
                    formatCOP(p.revenue),
                  ])}
                />
              ) : (
                <ResponsiveContainer width="100%" height={250}>
                  <BarChart data={data.by_product.slice(0, 10)} layout="vertical">
                    <CartesianGrid stroke="var(--color-border)" horizontal={false} />
                    <XAxis
                      type="number"
                      tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `$${Number(v) / 1000}k`}
                    />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={120}
                      tick={{ fill: "var(--color-muted-foreground)", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "var(--color-card)",
                        border: "1px solid var(--color-border)",
                        borderRadius: "var(--radius-md)",
                        color: "var(--color-card-foreground)",
                      }}
                      formatter={(value) => formatCOP(Number(value))}
                    />
                    <Bar dataKey="revenue" name="Ventas" fill="var(--color-primary)" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard title="Ventas por mesa">
              {showTable ? (
                <SimpleTable
                  headers={["Mesa", "Ordenes", "Ventas"]}
                  rows={data.by_table.map((t) => [
                    String(t.table_number),
                    String(t.paid_orders),
                    formatCOP(t.revenue),
                  ])}
                />
              ) : (
                <ResponsiveContainer width="100%" height={250}>
                  <BarChart data={data.by_table}>
                    <CartesianGrid stroke="var(--color-border)" vertical={false} />
                    <XAxis
                      dataKey="table_number"
                      tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                      axisLine={{ stroke: "var(--color-border)" }}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `$${Number(v) / 1000}k`}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "var(--color-card)",
                        border: "1px solid var(--color-border)",
                        borderRadius: "var(--radius-md)",
                        color: "var(--color-card-foreground)",
                      }}
                      formatter={(value) => formatCOP(Number(value))}
                    />
                    <Bar dataKey="revenue" name="Ventas" fill="var(--color-free)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>
        </>
      )}
    </div>
  );
}

function ChartCard({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">{title}</CardTitle>
      </CardHeader>
      <CardContent className="pt-0">{children}</CardContent>
    </Card>
  );
}

function SimpleTable({ headers, rows }: { headers: string[]; rows: string[][] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-muted-foreground">
            {headers.map((h) => (
              <th key={h} className="py-1.5 pr-2 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-border last:border-0">
              {row.map((cell, j) => (
                <td key={j} className="py-1.5 pr-2 tabular-nums">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
