"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Beer,
  BarChart3,
  KeyRound,
  LayoutGrid,
  LogOut,
  Menu,
  Settings,
  History,
  X,
} from "lucide-react";
import { useState } from "react";

import { ChangePasswordDialog } from "@/components/change-password-dialog";
import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerClose,
  DrawerContent,
  DrawerHeader,
  DrawerTitle,
  DrawerTrigger,
} from "@/components/ui/drawer";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";
import { useAuth } from "@/stores/auth";

const links = [
  { href: "/tables", label: "Mesas", icon: LayoutGrid },
  { href: "/orders", label: "Historial", icon: History },
  { href: "/report", label: "Reportes", icon: BarChart3 },
  { href: "/admin", label: "Admin", adminOnly: true, icon: Settings },
];

function Avatar({ name }: { name?: string | null }) {
  const initials = (name ?? "P")
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  return (
    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
      {initials}
    </div>
  );
}

function NavLink({
  href,
  label,
  icon: Icon,
  active,
  onClick,
  mobile = false,
}: {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  active: boolean;
  onClick?: () => void;
  mobile?: boolean;
}) {
  return (
    <Link
      href={href}
      onClick={onClick}
      aria-label={label}
      className={cn(
        "group inline-flex min-h-11 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        mobile ? "min-h-11 w-full justify-start text-base" : "",
        active
          ? "bg-primary text-primary-foreground shadow-sm"
          : "text-muted-foreground hover:bg-muted hover:text-foreground",
      )}
    >
      <Icon
        className={cn(
          "h-4 w-4 shrink-0",
          active
            ? "text-primary-foreground"
            : "text-muted-foreground/70 group-hover:text-muted-foreground",
        )}
      />
      <span className={cn("hidden lg:inline", mobile && "inline")}>
        {label}
      </span>
    </Link>
  );
}

export function Nav() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const visibleLinks = links.filter(
    (l) => !l.adminOnly || user?.role === "admin",
  );

  const doLogout = async () => {
    await logout();
    router.replace("/login");
  };

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-background/80 backdrop-blur-md shadow-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-2.5">
        <div className="flex items-center gap-4 lg:gap-6">
          <Link
            href="/tables"
            aria-label="Bolirana Los Bros"
            className="flex min-h-11 items-center gap-2"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary text-primary-foreground shadow-sm">
              <Beer className="h-4 w-4" />
            </div>
            <span className="hidden text-sm font-semibold text-foreground sm:inline">
              Bolirana Los Bros
            </span>
          </Link>

          {/* Escritorio / tablet: navegacion horizontal icono+texto o solo icono */}
          <nav className="hidden items-center gap-1 md:flex">
            {visibleLinks.map((l) => (
              <NavLink
                key={l.href}
                href={l.href}
                label={l.label}
                icon={l.icon}
                active={pathname.startsWith(l.href)}
              />
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <ThemeToggle />
          <ChangePasswordDialog
            trigger={
              <Button
                variant="ghost"
                size="icon"
                aria-label="Cambiar contraseña"
              >
                <KeyRound className="h-4 w-4" />
              </Button>
            }
          />
          <div className="flex items-center gap-2">
            <Avatar name={user?.name} />
            <div className="hidden sm:flex flex-col leading-tight">
              <span className="text-xs font-medium text-foreground">
                {user?.name ?? "Mesero"}
              </span>
              <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
                {user?.role}
              </span>
            </div>
          </div>

          <Button
            variant="outline"
            size="sm"
            className="group hidden md:inline-flex"
            onClick={doLogout}
          >
            <LogOut className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" />
            <span className="hidden sm:inline">Salir</span>
          </Button>

          {/* Movil: menu drawer */}
          <Drawer open={mobileOpen} onOpenChange={setMobileOpen}>
            <DrawerTrigger
              render={
                <Button
                  variant="outline"
                  size="icon"
                  className="md:hidden"
                  aria-label="Abrir menu"
                >
                  <Menu className="h-4 w-4" />
                </Button>
              }
            />
            <DrawerContent className="px-4 pb-6">
              <DrawerHeader className="flex-row items-center justify-between px-0">
                <DrawerTitle>Menú</DrawerTitle>
                <DrawerClose
                  render={
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Cerrar menu"
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  }
                />
              </DrawerHeader>
              <div className="flex items-center justify-between py-2">
                <span className="text-sm text-muted-foreground">Tema</span>
                <ThemeToggle />
              </div>
              <nav className="flex flex-col gap-1 py-2">
                {visibleLinks.map((l) => (
                  <NavLink
                    key={l.href}
                    href={l.href}
                    label={l.label}
                    icon={l.icon}
                    active={pathname.startsWith(l.href)}
                    mobile
                    onClick={() => setMobileOpen(false)}
                  />
                ))}
              </nav>
              <div className="mt-4 border-t border-border pt-4">
                <ChangePasswordDialog
                  trigger={
                    <Button
                      variant="outline"
                      className="mb-2 w-full justify-start gap-2"
                    >
                      <KeyRound className="h-4 w-4" />
                      Cambiar contraseña
                    </Button>
                  }
                />
                <Button
                  variant="outline"
                  className="w-full justify-start gap-2"
                  onClick={doLogout}
                >
                  <LogOut className="h-4 w-4" />
                  Cerrar sesion
                </Button>
              </div>
            </DrawerContent>
          </Drawer>
        </div>
      </div>
    </header>
  );
}
