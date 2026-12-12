"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { ResetPasswordDialog } from "@/components/reset-password-dialog";
import { useAuth } from "@/stores/auth";

export default function LoginPage() {
  const router = useRouter();
  const { user, login, error } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user) router.replace("/tables");
  }, [user, router]);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    const ok = await login(email, password);
    setSubmitting(false);
    if (ok) router.replace("/tables");
  };

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <div className="mx-auto mb-2 w-full max-w-60 overflow-hidden rounded-2xl ring-1 ring-border">
            <Image
              src="/logo.svg"
              alt="Bolirana Los Bros"
              width={240}
              height={193}
              priority
              unoptimized
              className="h-auto w-full"
            />
          </div>
          <CardTitle className="text-xl text-center">Ingreso</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="flex flex-col gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="tu@correo.com"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="password">Contraseña</Label>
              <Input
                id="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" disabled={submitting}>
              {submitting ? "Ingresando..." : "Ingresar"}
            </Button>
            <ResetPasswordDialog
              defaultEmail={email}
              onReset={setEmail}
              trigger={
                <Button
                  type="button"
                  variant="link"
                  className="min-h-11 text-sm"
                >
                  ¿Olvidaste tu contraseña?
                </Button>
              }
            />
          </form>
        </CardContent>
      </Card>
    </main>
  );
}
