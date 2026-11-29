"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { useTablesSocket } from "@/hooks/use-tables-socket";
import { tablesApi } from "@/lib/api";

const STATUS_COLORS: Record<string, string> = {
  free: "bg-free",
  occupied: "bg-occupied",
};

export default function TablesPage() {
  const queryClient = useQueryClient();
  const {
    data: tables = [],
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["tables"],
    queryFn: () => tablesApi.list(),
  });

  useTablesSocket((event) => {
    if (event.data.table_id) {
      void queryClient.invalidateQueries({ queryKey: ["tables"] });
    }
  });

  const libres = tables.filter((t) => t.status === "free").length;
  const ocupadas = tables.filter((t) => t.status === "occupied").length;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h1 className="text-lg font-semibold text-foreground">Mesas</h1>
        <p className="text-sm text-muted-foreground">
          {tables.length} mesas · {libres} libres · {ocupadas} ocupadas
        </p>
      </div>

      {isError && (
        <p className="rounded border border-destructive/20 bg-destructive/10 p-2 text-sm text-destructive">
          No se pudieron cargar las mesas. Revisa la conexion e intenta de
          nuevo.
        </p>
      )}

      {isLoading && (
        <p className="text-sm text-muted-foreground">Cargando mesas...</p>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
        {tables.map((t) => {
          const isFree = t.status === "free";
          const colorClass = STATUS_COLORS[t.status] ?? "bg-muted-foreground";
          const statusLabel = isFree ? "Libre" : "Ocupada";
          return (
            <Link
              key={t.id}
              href={`/tables/${t.id}`}
              className="group relative min-h-[88px] rounded-md border border-border bg-card p-4 shadow-sm transition-all hover:-translate-y-0.5 hover:border-border/80 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <div className="flex items-start justify-between">
                <div className="flex flex-col">
                  <span className="text-2xl font-semibold text-card-foreground">
                    {t.table_number}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {t.label ?? `Mesa ${t.table_number}`}
                  </span>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-background px-2 py-0.5 text-xs font-medium text-foreground shadow-sm">
                  <span className={`h-1.5 w-1.5 rounded-full ${colorClass}`} />
                  {statusLabel}
                </span>
              </div>
              <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground group-hover:text-foreground">
                <span>{isFree ? "Abrir orden" : "Ver orden"}</span>
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </div>
            </Link>
          );
        })}
      </div>

      {!isLoading && tables.length === 0 && (
        <div className="flex flex-col items-center justify-center gap-2 rounded-md border border-dashed border-border bg-card p-10 text-center shadow-sm">
          <p className="text-sm font-medium text-card-foreground">
            Aún no hay mesas
          </p>
          <p className="text-xs text-muted-foreground">
            Configura las mesas desde el apartado Admin.
          </p>
        </div>
      )}
    </div>
  );
}
