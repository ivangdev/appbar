"use client";

// Tablero de mesas (PDR ux_ui.table_management_ux): tanto admin como mesero
// crean, etiquetan, cierran y reutilizan mesas desde aqui, sin entrar a Admin.
// - Feedback optimista al crear/cerrar/etiquetar (useTableMutations).
// - El WebSocket mantiene el tablero al dia (coalescing + reconexion).
// - Al volver la pestana se refresca (useRefreshOnVisible).
// - Targets tactiles >= 44 px, foco visible y etiquetas en espanol.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { Archive, ArrowRight, Pencil, Plus, RotateCcw } from "lucide-react";
import { useCallback, useState } from "react";

import {
  TableFormDialog,
  type TableFormMode,
  type TableFormValues,
} from "@/components/tables/table-form-dialog";
import { useRefreshOnVisible } from "@/hooks/use-refresh-on-visible";
import { useTablesSocket } from "@/hooks/use-tables-socket";
import { useTableMutations } from "@/hooks/use-table-mutations";
import { Button } from "@/components/ui/button";
import { tablesApi } from "@/lib/api";
import { TABLE_STATUS_LABELS } from "@/lib/status";
import { businessTodayBogota, formatCOP } from "@/lib/utils";
import type { BarTable } from "@/lib/types";

const STATUS_COLORS: Record<string, string> = {
  free: "bg-free",
  occupied: "bg-occupied",
};

// Target tactil 44 px (HIG/Material; WCAG 2.2 AA exige minimo 24x24).
const MIN_H_44 = "min-h-11";

interface DialogState {
  open: boolean;
  mode: TableFormMode;
  title: string;
  description?: string;
  initialNumber: string;
  initialLabel: string;
  submitLabel: string;
  editingId: string | null;
}

const DIALOG_CLOSED: DialogState = {
  open: false,
  mode: "create",
  title: "Nueva mesa",
  initialNumber: "",
  initialLabel: "",
  submitLabel: "Crear mesa",
  editingId: null,
};
export default function TablesPage() {
  const queryClient = useQueryClient();
  const [view, setView] = useState<"active" | "archived">("active");
  const showArchived = view === "archived";
  const [dialog, setDialog] = useState<DialogState>(DIALOG_CLOSED);
  // Cada apertura de dialogo es una sesion nueva: el formulario remonta con
  // key={dialogSeq} y arranca con los valores iniciales (sin efectos).
  const [dialogSeq, setDialogSeq] = useState(0);
  const [dialogError, setDialogError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const {
    data: tables = [],
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["tables", showArchived],
    queryFn: () => tablesApi.list(showArchived),
    // include_inactive=true devuelve activas + archivadas: la vista filtra
    // localmente (PDR: showArchived es solo filtro local de la vista).
    select: (all) => all.filter((t) => t.is_active !== showArchived),
  });

  const invalidateTables = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["tables"] });
  }, [queryClient]);

  useTablesSocket(() => invalidateTables(), { onReconnect: invalidateTables });
  useRefreshOnVisible(invalidateTables);

  const openDialog = useCallback((state: DialogState) => {
    setDialogError(null);
    setDialogSeq((seq) => seq + 1);
    setDialog(state);
  }, []);

  const openCreate = useCallback(() => {
    openDialog({
      ...DIALOG_CLOSED,
      open: true,
      title: "Nueva mesa",
      description: "El numero debe ser unico entre las mesas activas.",
    });
  }, [openDialog]);

  const openReuse = useCallback(
    (table: BarTable) => {
      openDialog({
        ...DIALOG_CLOSED,
        open: true,
        title: `Reutilizar mesa ${table.table_number}`,
        description:
          "Se crea una mesa nueva con este numero: no hereda consumos del historial.",
        initialNumber: String(table.table_number),
      });
    },
    [openDialog],
  );

  const openEdit = useCallback(
    (table: BarTable) => {
      openDialog({
        ...DIALOG_CLOSED,
        open: true,
        mode: "edit",
        title: `Editar mesa ${table.table_number}`,
        initialNumber: String(table.table_number),
        initialLabel: table.label ?? "",
        submitLabel: "Guardar",
        editingId: table.id,
      });
    },
    [openDialog],
  );

  const handleMutationError = useCallback(
    (message: string | null) => {
      if (message === null) {
        setDialogError(null);
        setBanner(null);
        return;
      }
      if (dialog.open) setDialogError(message);
      else setBanner(message);
    },
    [dialog.open],
  );

  const { createTable, updateLabel, archiveTable, isBusy } = useTableMutations({
    onError: handleMutationError,
  });

  const handleSubmit = async (values: TableFormValues) => {
    try {
      if (dialog.mode === "edit" && dialog.editingId) {
        await updateLabel({ id: dialog.editingId, label: values.label });
      } else {
        await createTable({
          table_number: values.table_number,
          label: values.label,
        });
      }
      setDialog(DIALOG_CLOSED);
    } catch {
      // El mensaje ya quedo visible via onError: el dialogo queda abierto.
    }
  };

  const libres = tables.filter(
    (t) => t.status === "free" && t.is_active,
  ).length;
  const ocupadas = tables.filter((t) => t.status === "occupied").length;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div className="flex flex-col gap-1">
          <h1 className="text-lg font-semibold text-foreground">
            {showArchived ? "Mesas archivadas" : "Mesas"}
          </h1>
          {showArchived ? (
            <p className="text-sm text-muted-foreground">
              {tables.length} mesas cerradas · sus ordenes viven en Historial
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">
              {tables.length} mesas · {libres} libres · {ocupadas} ocupadas
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex gap-1">
            <Button
              size="sm"
              variant={view === "active" ? "default" : "outline"}
              className={MIN_H_44}
              aria-pressed={view === "active"}
              onClick={() => setView("active")}
            >
              Activas
            </Button>
            <Button
              size="sm"
              variant={view === "archived" ? "default" : "outline"}
              className={MIN_H_44}
              aria-pressed={view === "archived"}
              onClick={() => setView("archived")}
            >
              <Archive className="mr-1 h-4 w-4" /> Archivadas
            </Button>
          </div>
          <Button className={MIN_H_44} onClick={openCreate}>
            <Plus className="mr-1 h-4 w-4" /> Nueva mesa
          </Button>
        </div>
      </div>

      {banner && (
        <p
          role="alert"
          className="rounded border border-destructive/20 bg-destructive/10 p-2 text-sm text-destructive"
        >
          {banner}
        </p>
      )}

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
          const statusLabel = TABLE_STATUS_LABELS[t.status];
          const pendingPrevDay =
            t.active_order_business_date !== undefined &&
            t.active_order_business_date !== null &&
            t.active_order_business_date < businessTodayBogota();
          const pendingWeekday = pendingPrevDay
            ? new Intl.DateTimeFormat("es-CO", {
                timeZone: "America/Bogota",
                weekday: "short",
              }).format(new Date(`${t.active_order_business_date}T12:00:00Z`))
            : null;
          const cardBody = (
            <>
              <div className="flex items-start justify-between">
                <div className="flex flex-col">
                  <span className="text-2xl font-semibold text-card-foreground">
                    {t.table_number}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {t.label ?? `Mesa ${t.table_number}`}
                    {!t.is_active && (
                      <span className="ml-1 text-destructive">· archivada</span>
                    )}
                  </span>
                  {pendingPrevDay && (
                    <span className="mt-1 inline-flex w-fit max-w-full flex-wrap items-center rounded-full border border-destructive/50 bg-card px-2 py-0.5 text-xs font-medium text-card-foreground">
                      Pendiente ({pendingWeekday}) ·{" "}
                      {formatCOP(t.active_order_amount_due ?? 0)}
                    </span>
                  )}
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-background px-2 py-0.5 text-xs font-medium text-foreground shadow-sm">
                  <span className={`h-1.5 w-1.5 rounded-full ${colorClass}`} />
                  {statusLabel}
                </span>
              </div>
              <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground group-hover:text-foreground">
                <span>
                  {t.is_active
                    ? isFree
                      ? "Abrir orden"
                      : "Ver orden"
                    : "Mesa cerrada"}
                </span>
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </div>
            </>
          );

          return (
            <div
              key={t.id}
              className="flex flex-col overflow-hidden rounded-md border border-border bg-card shadow-sm"
            >
              {t.is_active ? (
                <Link
                  href={`/tables/${t.id}`}
                  className="group block p-4 transition-all hover:-translate-y-0.5 hover:border-border/80 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {cardBody}
                </Link>
              ) : (
                <div className="p-4 opacity-90">{cardBody}</div>
              )}
              <div className="mt-auto flex flex-wrap gap-2 border-t border-border p-2">
                {t.is_active && (
                  <Button
                    variant="outline"
                    size="sm"
                    className={`flex-1 ${MIN_H_44}`}
                    disabled={isBusy || !isFree}
                    title={
                      isFree ? undefined : "Solo se puede cerrar una mesa libre"
                    }
                    aria-label={`Cerrar mesa ${t.table_number}`}
                    onClick={() => {
                      void archiveTable(t.id);
                    }}
                  >
                    Cerrar mesa
                  </Button>
                )}
                {t.is_active && (
                  <Button
                    variant="outline"
                    size="sm"
                    className={MIN_H_44}
                    disabled={isBusy}
                    aria-label={`Editar mesa ${t.table_number}`}
                    onClick={() => openEdit(t)}
                  >
                    <Pencil className="mr-1 h-4 w-4" /> Editar
                  </Button>
                )}
                {!t.is_active && (
                  <Button
                    size="sm"
                    className={`flex-1 ${MIN_H_44}`}
                    disabled={isBusy}
                    aria-label={`Reutilizar mesa ${t.table_number}`}
                    onClick={() => openReuse(t)}
                  >
                    <RotateCcw className="mr-1 h-4 w-4" /> Reutilizar mesa{" "}
                    {t.table_number}
                  </Button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {!isLoading && tables.length === 0 && (
        <div className="flex flex-col items-center justify-center gap-3 rounded-md border border-dashed border-border bg-card p-10 text-center shadow-sm">
          <p className="text-sm font-medium text-card-foreground">
            {showArchived ? "No hay mesas archivadas" : "Aun no hay mesas"}
          </p>
          <p className="text-xs text-muted-foreground">
            {showArchived
              ? "Las mesas pagadas o cerradas aparecen aqui."
              : "Toca el boton para crear la primera mesa."}
          </p>
          {!showArchived && (
            <Button className={MIN_H_44} onClick={openCreate}>
              <Plus className="mr-1 h-4 w-4" /> Nueva mesa
            </Button>
          )}
        </div>
      )}

      <TableFormDialog
        key={dialogSeq}
        open={dialog.open}
        onOpenChange={(open) => {
          setDialogError(null);
          setDialog(open ? { ...dialog, open } : DIALOG_CLOSED);
        }}
        mode={dialog.mode}
        title={dialog.title}
        description={dialog.description}
        submitLabel={dialog.submitLabel}
        initialNumber={dialog.initialNumber}
        initialLabel={dialog.initialLabel}
        pending={isBusy}
        error={dialogError}
        onSubmit={handleSubmit}
      />
    </div>
  );
}
