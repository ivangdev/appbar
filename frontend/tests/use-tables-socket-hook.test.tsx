// @vitest-environment jsdom
// Tests de comportamiento del hook WebSocket: coalescing de eventos,
// reconexion con invalidacion y cierre 1008 (sesion expirada).
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { TableEvent } from "@/lib/types";

import { useTablesSocket } from "@/hooks/use-tables-socket";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  url: string;
  onopen: (() => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  receive(data: string): void {
    this.onmessage?.({ data });
  }

  closeWith(code: number): void {
    this.onclose?.({ code });
  }

  close(): void {
    // Cierre simulado sin evento (el hook lo usa al desmontar).
  }

  open(): void {
    this.onopen?.();
  }
}

const wsEvent = (type: string): string =>
  JSON.stringify({ type, data: { table_id: "t-1", table_number: 1 } });

beforeEach(() => {
  vi.useFakeTimers();
  FakeWebSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeWebSocket as unknown as typeof WebSocket);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("useTablesSocket (hook)", () => {
  it("una rafaga de mensajes dispara UN solo onEvent (coalescing, con el ultimo evento)", () => {
    const onEvent = vi.fn();
    renderHook(() => useTablesSocket(onEvent));
    const ws = FakeWebSocket.instances.at(-1)!;
    ws.open();

    act(() => {
      ws.receive(wsEvent("table_created"));
      ws.receive(wsEvent("table_status_update"));
      ws.receive(wsEvent("table_archived"));
    });

    // Dentro de la rafaga todavia no se ha llamado.
    expect(onEvent).not.toHaveBeenCalled();

    act(() => {
      vi.advanceTimersByTime(100);
    });

    expect(onEvent).toHaveBeenCalledTimes(1);
    expect((onEvent.mock.calls[0][0] as TableEvent).type).toBe(
      "table_archived",
    );
  });

  it("la primera conexion NO llama onReconnect; una reconexion si", () => {
    const onEvent = vi.fn();
    const onReconnect = vi.fn();
    renderHook(() => useTablesSocket(onEvent, { onReconnect }));
    const first = FakeWebSocket.instances.at(-1)!;

    first.open();
    expect(onReconnect).not.toHaveBeenCalled();

    // Caida inesperada -> backoff de 2s -> reconecta.
    first.closeWith(1006);
    act(() => {
      vi.advanceTimersByTime(2_000);
    });

    const second = FakeWebSocket.instances.at(-1)!;
    expect(second).not.toBe(first);
    second.open();
    expect(onReconnect).toHaveBeenCalledTimes(1);
  });

  it("el backoff crece (2s, 4s, 8s) entre reintentos", () => {
    renderHook(() => useTablesSocket(vi.fn()));
    const first = FakeWebSocket.instances.at(-1)!;

    first.closeWith(1006);
    act(() => {
      vi.advanceTimersByTime(1_999);
    });
    expect(FakeWebSocket.instances).toHaveLength(1); // aun no reconecta
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(FakeWebSocket.instances).toHaveLength(2);

    FakeWebSocket.instances.at(-1)!.closeWith(1006);
    act(() => {
      vi.advanceTimersByTime(3_999);
    });
    expect(FakeWebSocket.instances).toHaveLength(2);
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(FakeWebSocket.instances).toHaveLength(3);
  });

  it("un cierre 1008 no reconecta y avisa 'posbar:unauthorized'", () => {
    const unauthorized = vi.fn();
    window.addEventListener("posbar:unauthorized", unauthorized);

    renderHook(() => useTablesSocket(vi.fn()));
    const ws = FakeWebSocket.instances.at(-1)!;
    ws.open();
    ws.closeWith(1008);

    act(() => {
      vi.advanceTimersByTime(30_000);
    });

    expect(unauthorized).toHaveBeenCalledTimes(1);
    expect(FakeWebSocket.instances).toHaveLength(1); // sin reintento

    window.removeEventListener("posbar:unauthorized", unauthorized);
  });
});
