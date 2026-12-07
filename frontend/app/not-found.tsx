import Link from "next/link";

import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-3 p-6 text-center">
      <h1 className="text-lg font-semibold">Página no encontrada</h1>
      <p className="max-w-sm text-sm text-muted-foreground">
        La dirección que abriste no existe en el POS.
      </p>
      <Button render={<Link href="/tables" />}>Ir al tablero</Button>
    </main>
  );
}
