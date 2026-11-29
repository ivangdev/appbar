"use client";

import { useEffect } from "react";

import { useThemeStore } from "@/stores/theme";

/**
 * Mantener el DOM y el store sincronizados:
 * - aplica la clase .dark / color-scheme al montar (por si el script inline no corrio),
 * - reacciona a cambios del sistema mientras theme === "system".
 */
export function ThemeSync() {
  const theme = useThemeStore((s) => s.theme);

  useEffect(() => {
    const apply = () => {
      const system = window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
      const resolved = theme === "system" ? system : theme;
      useThemeStore.setState({ resolved });
      document.documentElement.classList.toggle("dark", resolved === "dark");
      document.documentElement.style.colorScheme = resolved;
    };

    apply();

    if (theme !== "system") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, [theme]);

  return null;
}
