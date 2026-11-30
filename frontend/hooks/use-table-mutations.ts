"use client";

// Mutaciones del tablero de mesas con actualizacion optimista (PDR
// ux_ui.table_management_ux: feedback optimista durante crear/cerrar; el WS
// mantiene el tablero al dia). El cache canonico es ['tables'] con
// showArchived (true/false) como filtro de vista.
//
// - crear: agrega la mesa a la vista activa al instante.
// - etiquetar: parchea el label en todas las vistas ['tables'].
// - cerrar: saca la mesa de activas y la deja marcada en archivadas.
// Si la API rechaza, el cache se revierte y onError recibe el mensaje.
import {
  useMutation,
  useQueryClient,
  type QueryKey,
} from "@tanstack/react-query";

import { apiError, tablesApi } from "@/lib/api";
import type { BarTable } from "@/lib/types";

interface TableMutationsHandlers {
  onError?: (message: string | null) => void;
}

type Snapshot = [QueryKey, BarTable[] | undefined];

function sortByNumber(tables: BarTable[]): BarTable[] {
  return [...tables].sort((a, b) => a.table_number - b.table_number);
}

function tempId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `temp-${Date.now()}-${Math.random()}`;
}

export function useTableMutations(handlers?: TableMutationsHandlers) {
  const qc = useQueryClient();
  const onError = handlers?.onError;

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: ["tables"] });
  };

  const snapshotCaches = (): Snapshot[] =>
    qc.getQueriesData<BarTable[]>({ queryKey: ["tables"] });

  const restoreCaches = (snapshots: Snapshot[]): void => {
    for (const [key, data] of snapshots) qc.setQueryData(key, data);
  };

  const createTable = useMutation({
    mutationFn: (input: { table_number: number; label: string | null }) =>
      tablesApi.create(input),
    onMutate: async (input) => {
      await qc.cancelQueries({ queryKey: ["tables"] });
      const snapshots = snapshotCaches();
      const optimistic: BarTable = {
        id: tempId(),
        table_number: input.table_number,
        label: input.label,
        status: "free",
        is_active: true,
        archived_at: null,
      };
      const active = qc.getQueryData<BarTable[]>(["tables", false]) ?? [];
      qc.setQueryData<BarTable[]>(["tables", false], (old) =>
        sortByNumber([...(old ?? active), optimistic]),
      );
      return { snapshots, tempId: optimistic.id };
    },
    // Parche con la respuesta del servidor: la fila temporal desaparece al
    // instante, asi Editar/Cerrar sobre la mesa recien creada usan el id real
    // aunque el refetch tarde (404 evitado).
    onSuccess: (serverTable, _vars, ctx) => {
      for (const [key] of ctx?.snapshots ?? []) {
        qc.setQueryData<BarTable[]>(key, (old) =>
          (old ?? []).map((t) => (t.id === ctx?.tempId ? serverTable : t)),
        );
      }
      onError?.(null);
    },
    onError: (e, _vars, ctx) => {
      if (ctx) restoreCaches(ctx.snapshots);
      onError?.(apiError(e));
    },
    onSettled: invalidate,
  });

  const updateLabel = useMutation({
    mutationFn: (input: { id: string; label: string | null }) =>
      tablesApi.update(input.id, { label: input.label }),
    onMutate: async (input) => {
      await qc.cancelQueries({ queryKey: ["tables"] });
      const snapshots = snapshotCaches();
      for (const [key] of snapshots) {
        qc.setQueryData<BarTable[]>(key, (old) =>
          (old ?? []).map((t) =>
            t.id === input.id ? { ...t, label: input.label } : t,
          ),
        );
      }
      return { snapshots };
    },
    onSuccess: () => onError?.(null),
    onError: (e, _vars, ctx) => {
      if (ctx) restoreCaches(ctx.snapshots);
      onError?.(apiError(e));
    },
    onSettled: invalidate,
  });

  const archiveTable = useMutation({
    mutationFn: (id: string) => tablesApi.archive(id),
    onMutate: async (id) => {
      await qc.cancelQueries({ queryKey: ["tables"] });
      const snapshots = snapshotCaches();
      // La mesa puede estar en la vista activa, en la archivada o en ambas
      // caches: la buscamos en cualquier snapshot antes de tocar los caches.
      const target = snapshots
        .map(([, data]) => data ?? [])
        .flat()
        .find((t) => t.id === id);
      if (!target) return { snapshots };
      const archivedNow: BarTable = {
        id: target.id,
        table_number: target.table_number,
        label: target.label,
        status: "free",
        is_active: false,
        archived_at: target.archived_at ?? new Date().toISOString(),
      };
      for (const [key] of snapshots) {
        const showArchived = key[key.length - 1] === true;
        qc.setQueryData<BarTable[]>(key, (old) => {
          const tables = old ?? [];
          if (showArchived) {
            // Vista archivadas: queda (o aparece) ya cerrada.
            return tables.some((t) => t.id === id)
              ? tables.map((t) => (t.id === id ? archivedNow : t))
              : [...tables, archivedNow];
          }
          // Vista activas: desaparece del tablero.
          return tables.filter((t) => t.id !== id);
        });
      }
      return { snapshots };
    },
    onSuccess: () => onError?.(null),
    onError: (e, _vars, ctx) => {
      if (ctx) restoreCaches(ctx.snapshots);
      onError?.(apiError(e));
    },
    onSettled: invalidate,
  });

  return {
    createTable: (input: { table_number: number; label: string | null }) =>
      createTable.mutateAsync(input),
    updateLabel: (input: { id: string; label: string | null }) =>
      updateLabel.mutateAsync(input),
    archiveTable: (id: string) => archiveTable.mutateAsync(id),
    isBusy:
      createTable.isPending || updateLabel.isPending || archiveTable.isPending,
  };
}
