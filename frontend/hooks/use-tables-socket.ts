"use client";

// Hook WebSocket al tablero de mesas. La autenticacion viaja en la cookie
// HttpOnly del handshake (el navegador la adjunta automaticamente); NUNCA se
// pasa el token por la URL.
//
// Coalescing (PDR ux_ui.realtime): una rafaga de eventos produce UNA sola
// llamada a onEvent (con el ultimo). Asi una explosion de broadcasts no
// dispara muchas invalidaciones seguidas.
import { useEffect, useRef } from "react";

import type { TableEvent } from "@/lib/types";

/** URL del canal WS. En prod (mismo origen tras Caddy) usa el origin actual. */
export function tablesSocketUrl(): string {
  const base =
    process.env.NEXT_PUBLIC_API_URL ||
    (typeof window !== "undefined" ? window.location.origin : "");
  return base.replace(/^http/, "ws") + "/ws/tables";
}

const COALESCE_MS = 60;

export function useTablesSocket(
  onEvent: (event: TableEvent) => void,
  options?: { onReconnect?: () => void },
): void {
  const handler = useRef(onEvent);
  const onReconnect = useRef(options?.onReconnect);

  useEffect(() => {
    handler.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    onReconnect.current = options?.onReconnect;
  }, [options?.onReconnect]);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let closed = false;
    let hadError = false;
    let retry: ReturnType<typeof setTimeout>;
    let coalesce: ReturnType<typeof setTimeout>;
    let attempt = 0;
    let lastEvent: TableEvent | null = null;

    const flush = () => {
      coalesce = 0 as unknown as ReturnType<typeof setTimeout>;
      if (lastEvent) handler.current(lastEvent);
      lastEvent = null;
    };

    const connect = () => {
      socket = new WebSocket(tablesSocketUrl());
      socket.onopen = () => {
        // Si venimos de una caida, el cache puede tener datos fantasma:
        // avisa para que la pantalla refresque (PDR ux_ui.realtime.reconnect).
        if (hadError) onReconnect.current?.();
        hadError = false;
        attempt = 0;
      };
      socket.onmessage = (msg) => {
        try {
          lastEvent = JSON.parse(msg.data as string) as TableEvent;
        } catch {
          return; // ignora mensajes no-JSON
        }
        clearTimeout(coalesce);
        coalesce = setTimeout(flush, COALESCE_MS);
      };
      socket.onclose = (event) => {
        if (closed) return;
        // 1008 = politica de la app: token ausente/expirado o usuario inactivo.
        if (event.code === 1008) {
          closed = true;
          window.dispatchEvent(new Event("posbar:unauthorized"));
          return;
        }
        // Reconexion con backoff progresivo (2s, 4s, 8s, max 10s).
        hadError = true;
        attempt += 1;
        retry = setTimeout(
          connect,
          Math.min(10_000, 2_000 * 2 ** (attempt - 1)),
        );
      };
    };

    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      clearTimeout(coalesce);
      socket?.close();
    };
  }, []);
}
