"use client";

// Llama al callback cada vez que la pestana vuelve a estar visible
// (evento visibilitychange). PDR ux_ui.realtime: al volver la pestana se
// refrescan las queries para no mostrar datos fantasma.
import { useEffect, useRef } from "react";

export function useRefreshOnVisible(refresh: () => void): void {
  const handler = useRef(refresh);

  useEffect(() => {
    handler.current = refresh;
  }, [refresh]);

  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible") handler.current();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, []);
}
