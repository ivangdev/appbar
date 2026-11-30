// @vitest-environment jsdom
// Tests de las mutaciones optimistas del tablero de mesas:
// - crear: agrega al cache de activas al instante (feedback visual).
// - etiquetar: parchea el label en todos los caches ['tables'].
// - cerrar: saca la mesa de activas y la marca en archivadas.
// - si la API rechaza, el cache se revierte y onError recibe el mensaje.
// - al resolver, la invalidacion refetcha y el cache queda con los datos
//   del servidor (la sonda useQuery mantiene las queries activas).
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api", () => ({
  apiError: (e: unknown) =>
    e instanceof Error ? e.message : "Error inesperado",
  tablesApi: {
    list: vi.fn().mockResolvedValue([]),
    create: vi.fn(),
    update: vi.fn(),
    archive: vi.fn(),
    remove: vi.fn(),
  },
}));

import { tablesApi } from "@/lib/api";
import type { BarTable } from "@/lib/types";

import { useTableMutations } from "@/hooks/use-table-mutations";

const activeTable: BarTable = {
  id: "t-1",
  table_number: 1,
  label: "Ventana",
  status: "occupied",
  is_active: true,
  archived_at: null,
};

/** Sonda: mantiene las queries ['tables'] activas para que la invalidacion
 * dispare refetch real, como en la app. */
function QueryProbe() {
  useQuery({
    queryKey: ["tables", false],
    queryFn: () => tablesApi.list(false),
  });
  useQuery({ queryKey: ["tables", true], queryFn: () => tablesApi.list(true) });
  return null;
}

function makeWrapper(qc: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={qc}>
        <QueryProbe />
        {children}
      </QueryClientProvider>
    );
  };
}

function makeClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { staleTime: Infinity, retry: false } },
  });
}

function setupCache(qc: QueryClient): void {
  qc.setQueryData(["tables", false], [activeTable]);
  qc.setQueryData<BarTable[]>(["tables", true], []);
}

function never<T>(): Promise<T> {
  return new Promise(() => {});
}

function renderMutations(
  qc: QueryClient,
  onError: (m: string | null) => void = vi.fn(),
) {
  const render = renderHook(() => useTableMutations({ onError }), {
    wrapper: makeWrapper(qc),
  });
  return { ...render, onError };
}

beforeEach(() => {
  vi.mocked(tablesApi.create).mockReset();
  vi.mocked(tablesApi.update).mockReset();
  vi.mocked(tablesApi.archive).mockReset();
  vi.mocked(tablesApi.list).mockReset();
  vi.mocked(tablesApi.list).mockResolvedValue([]);
});

describe("useTableMutations", () => {
  it("crear agrega la mesa al cache optimista de activas", async () => {
    const qc = makeClient();
    setupCache(qc);
    vi.mocked(tablesApi.create).mockReturnValue(never());
    const { result } = renderMutations(qc);

    act(() => {
      void result.current.createTable({ table_number: 9, label: "Terraza" });
    });

    await waitFor(() => {
      const cached = qc.getQueryData<BarTable[]>(["tables", false]) ?? [];
      expect(
        cached.some((t) => t.table_number === 9 && t.label === "Terraza"),
      ).toBe(true);
    });
  });

  it("crear con error revierte el cache y reporta el mensaje", async () => {
    const qc = makeClient();
    setupCache(qc);
    // El server mantiene la mesa 1 (el fallo no la borro): asi responde el refetch.
    vi.mocked(tablesApi.list).mockResolvedValue([activeTable]);
    vi.mocked(tablesApi.create).mockRejectedValue(new Error("conflict"));
    const onError = vi.fn();
    const { result } = renderMutations(qc, onError);

    await act(async () => {
      await result.current
        .createTable({ table_number: 9, label: null })
        .catch(() => {});
    });

    await waitFor(() => {
      const cached = qc.getQueryData<BarTable[]>(["tables", false]) ?? [];
      expect(cached.some((t) => t.table_number === 9)).toBe(false);
      expect(cached).toHaveLength(1);
    });
    expect(onError).toHaveBeenCalledWith("conflict");
  });

  it("etiquetar cambia el label optimistamente en todos los caches", async () => {
    const qc = makeClient();
    setupCache(qc);
    const archived = {
      ...activeTable,
      is_active: false,
      archived_at: "2026-01-01T00:00:00Z",
    };
    qc.setQueryData<BarTable[]>(["tables", true], [archived]);
    vi.mocked(tablesApi.update).mockReturnValue(never());
    const { result } = renderMutations(qc);

    act(() => {
      void result.current.updateLabel({ id: "t-1", label: "Terraza 1" });
    });

    await waitFor(() => {
      for (const view of [false, true] as const) {
        const cached = qc.getQueryData<BarTable[]>(["tables", view]) ?? [];
        expect(cached.find((t) => t.id === "t-1")?.label).toBe("Terraza 1");
      }
    });
  });

  it("cerrar saca la mesa de activas y la marca en archivadas", async () => {
    const qc = makeClient();
    setupCache(qc);
    vi.mocked(tablesApi.archive).mockReturnValue(never());
    const { result } = renderMutations(qc);

    act(() => {
      void result.current.archiveTable("t-1");
    });

    await waitFor(() => {
      const active = qc.getQueryData<BarTable[]>(["tables", false]) ?? [];
      const archivedView = qc.getQueryData<BarTable[]>(["tables", true]) ?? [];
      expect(active.some((t) => t.id === "t-1")).toBe(false);
      const inArchived = archivedView.find((t) => t.id === "t-1");
      expect(inArchived?.is_active).toBe(false);
      expect(inArchived?.status).toBe("free");
      expect(inArchived?.archived_at).toBeTruthy();
    });
  });

  it("cerrar con error revierte y reporta el mensaje", async () => {
    const qc = makeClient();
    setupCache(qc);
    vi.mocked(tablesApi.list).mockResolvedValue([activeTable]);
    vi.mocked(tablesApi.archive).mockRejectedValue(new Error("409"));
    const onError = vi.fn();
    const { result } = renderMutations(qc, onError);

    await act(async () => {
      await result.current.archiveTable("t-1").catch(() => {});
    });

    await waitFor(() => {
      const active = qc.getQueryData<BarTable[]>(["tables", false]) ?? [];
      expect(active.some((t) => t.id === "t-1")).toBe(true);
    });
    expect(onError).toHaveBeenCalledWith("409");
  });

  it("al resolver refetcha: el cache queda con los datos del servidor", async () => {
    const qc = makeClient();
    setupCache(qc);
    const serverTable: BarTable = {
      id: "srv-9",
      table_number: 9,
      label: "Servidor",
      status: "free",
      is_active: true,
      archived_at: null,
    };
    vi.mocked(tablesApi.list).mockResolvedValue([serverTable]);
    vi.mocked(tablesApi.create).mockResolvedValue(serverTable);
    const onError = vi.fn();
    const { result } = renderMutations(qc, onError);

    await act(async () => {
      await result.current.createTable({ table_number: 9, label: "Servidor" });
    });

    await waitFor(() => {
      expect(qc.getQueryData<BarTable[]>(["tables", false])).toEqual([
        serverTable,
      ]);
    });
    expect(onError).toHaveBeenCalledWith(null);
  });

  it("al resolver reemplaza la fila temporal por la del servidor (sin refetch)", async () => {
    const qc = makeClient();
    setupCache(qc);
    const serverTable: BarTable = {
      id: "srv-9",
      table_number: 9,
      label: "Servidor",
      status: "free",
      is_active: true,
      archived_at: null,
    };
    // El refetch nunca responde: el parche con la respuesta del servidor es
    // lo que elimina la fila temporal (evita actuar sobre un id inexistente).
    vi.mocked(tablesApi.list).mockReturnValue(never());
    vi.mocked(tablesApi.create).mockResolvedValue(serverTable);
    const { result } = renderMutations(qc);

    await act(async () => {
      await result.current.createTable({ table_number: 9, label: "Servidor" });
    });

    const cached = qc.getQueryData<BarTable[]>(["tables", false]) ?? [];
    expect(cached.some((t) => t.id === "srv-9")).toBe(true);
    expect(cached.some((t) => t.id.startsWith("temp-"))).toBe(false);
  });
});
