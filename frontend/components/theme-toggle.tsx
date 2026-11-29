"use client";

import { Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import { useThemeStore } from "@/stores/theme";

const emptySubscribe = () => () => {};

/**
 * Toggle claro/oscuro. El icono se resuelve solo tras el montaje para
 * evitar mismatch de hidratacion (el script inline ya aplico la clase).
 */
export function ThemeToggle() {
  const mounted = useSyncExternalStore(emptySubscribe, () => true, () => false);
  const resolved = useThemeStore((s) => s.resolved);
  const toggle = useThemeStore((s) => s.toggle);

  const isDark = mounted && resolved === "dark";

  return (
    <Button
      variant="outline"
      size="icon"
      aria-label={isDark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
      aria-pressed={isDark}
      onClick={toggle}
      className="relative"
    >
      <Sun
        className={`absolute h-4 w-4 transition-all ${
          isDark
            ? "scale-0 rotate-90 opacity-0"
            : "scale-100 rotate-0 opacity-100"
        }`}
      />
      <Moon
        className={`absolute h-4 w-4 transition-all ${
          isDark
            ? "scale-100 rotate-0 opacity-100"
            : "scale-0 -rotate-90 opacity-0"
        }`}
      />
    </Button>
  );
}
