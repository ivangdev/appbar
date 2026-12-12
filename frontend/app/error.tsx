"use client";

import { useEffect } from "react";

import { Button } from "@/components/ui/button";

/**
 * Error boundary global de la app (App Router exige que sea cliente).
 * Muestra un mensaje breve y permite reintentar el render del segmento.
 */
export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // En produccion el detalle no se muestra al usuario; queda en consola.
    console.error(error);
  }, [error]);

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-3 p-6 text-center">
      <h1 className="text-lg font-semibold">Algo salió mal</h1>
      <p className="max-w-sm text-sm text-muted-foreground">
        Ocurrió un error inesperado. Intenta de nuevo; si persiste, recarga la
        página.
      </p>
      <Button onClick={reset}>Reintentar</Button>
    </main>
  );
}
