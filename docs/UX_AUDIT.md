# Auditoría UX/UI — Responsive + Dark Mode (Fase U1)

Fecha: 2026-11-29 · Stack: Next.js 16 + Tailwind v4 + shadcn/base-ui + Zustand
· Frontend actual v1.5.0.

> **Documento histórico (pre-rebrand):** en v1.7.1 el producto pasó a llamarse
> **Bolirana Los Bros**. Este informe conserva nombres y capturas de la época.

Método: subagent `explore` (auditoría de código) + skill `webapp-testing`
(Playwright/Chromium, capturas y métricas de desbordamiento).

Artefactos visuales: `/tmp/opencode/ux-before/` (capturas por viewport y
`ux-before.json`). Este documento queda versionado como referencia del estado
**antes**.

## Veredicto general

- **Dark mode:** los tokens `.dark` existen en `globals.css`, pero **la app es
  light-only**: nadie añade la clase, no hay provider/toggle/persistencia y hay
  un bloqueador crítico que hace que el fondo nunca cambie.
- **Responsive:** el grid de mesas funciona en móvil, pero **el `Nav` global
  desborda horizontalmente en todas las pantallas desde 360–390 px**, y las
  tablas/formularios de Admin están pensados para escritorio.
- **Objetivo principal:** tokens semánticos + tema persistente + reflow móvil
  con tap targets adecuados, sin romper el flujo de cobro del mesero.

## Evidencia medída (390 px, Chromium)

| Pantalla | overflow horizontal |
|---|---:|
| `/tables` | 151 px |
| `/admin` (categorías/productos/inventario) | 151 px |
| `/report` | 151 px |
| `/orders` | 151 px |

El mismo valor en todas confirma que el offender es el **header global**, no
cada página.

Preview manual de `.dark` aplicado vía JS: el `body` conserva
`rgb(248, 250, 252)` (claro) → evidencia del bug de capas en `globals.css`.

## P0 — bloqueadores

| # | Hallazgo | Archivo/línea | Impacto |
|---|---|---|---|
| P0.1 | `body { background-color:#f8fafc; color:#0f172a; }` está **fuera de `@layer`**, así que gana sobre `@apply bg-background text-foreground` y anula el fondo oscuro | `app/globals.css` 12–15 vs 133–135 | Dark mode imposible |
| P0.2 | `tailwind.config.js` es **código muerto** en Tailwind v4 (no hay `@config`) con paleta “neutral-retro” contradictoria | `tailwind.config.js` 1–39 | Confusión; clases ilusorias |
| P0.3 | No hay ThemeProvider, toggle, store ni script anti-FOUC; `<html>` nunca recibe `.dark` | `app/layout.tsx` 21, `app/providers.tsx`, `components/nav.tsx` | Tema no existe |
| P0.4 | Superficies estructurales con colores hardcodeados sin `dark:`: card, badge, nav | `ui/card.tsx` 13/28/38/48/68; `ui/badge.tsx` 12–21; `nav.tsx` 26–76 | Fragmentos claros sobre oscuro |
| P0.5 | `Nav` no colapsa en móvil: logo + 4 links + avatar + logout → overflow horizontal global | `components/nav.tsx` 40–69 | 151 px de scroll en 390 px |
| P0.6 | Tabla de productos (8 columnas) sin contenedor `overflow-x-auto`; edición mete inputs dentro de celdas | `app/(dash)/admin/page.tsx` 390–588 | Admin inservible en móvil |

## P1 — visibles

| # | Hallazgo | Archivo/línea | Acción propuesta |
|---|---|---|---|
| P1.1 | Tokens de estado hardcodeados: `bg-red-50`, banner verde, `text-green-600`, `text-red-600`, etc. | tables, tables/[id], orders, report, admin, login | Mapear a `destructive` / `success` / tokens dark |
| P1.2 | Hex `#3F51B5` / `#E67E22` / `#9CA3AF` para mesas vía `style` | `tables/page.tsx` 11–13, 73 | Convertir a variables `--free/--occupied/--paid` |
| P1.3 | `Select` nativo sin `dark:`; `Label` slate | `ui/input.tsx` 24/37 | Variantes y `color-scheme` |
| P1.4 | Scrollbar y focus `slate-300` + `theme(colors.slate.300)` v3 | `globals.css` 139–156; `nav.tsx` 58 | Usar `--border`/`--ring` |
| P1.5 | Tap targets casi todos < 44 px (`h-8`=32, `size="sm"`=28) | `ui/button.tsx` 21–33 + uso en flows | Añadir size táctil `h-11` en controles críticos |
| P1.6 | Orden falta breakpoint `md` (resumen apilado en tablet) | `tables/[id]/page.tsx` 290 | 2 columnas en tablet |
| P1.7 | `min-h-screen` en login | `login/page.tsx` 31 | `min-h-dvh` |
| P1.8 | Tabs Admin sin wrap/scroll horizontal | `admin/page.tsx` 39–53 | `overflow-x-auto` + safe-area |
| P1.9 | Bug: `<Badge variant="destructive">` no existe en badge → “bajo” gris | `admin/page.tsx` 521 + `ui/badge.tsx` 11–21 | Crear variant destructivo tokenizado |

## P2 — higiene y cobertura

| # | Hallazgo | Detalle |
|---|---|---|
| P2.1 | Componentes “muertos” | `ui/table.tsx`, `select`, `avatar`, `drawer`, `progress`, `tooltip` no se importan; el propio `Table` tiene el `overflow-x-auto` que falta |
| P2.2 | Dependencia sospechosa `cn` | se importa desde paquete `cn` en vez de usar `clsx`+`tailwind-merge` ya instalados; verificar antes de depender para dark |
| P2.3 | Viewport metadata | `layout.tsx` sin `viewport`, `themeColor`, `color-scheme` |
| P2.4 | Loading states | “Cargando...” sin skeleton/tokenizado |
| P2.5 | Tests | Vitest es node-only (sin component tests); Playwright solo Desktop + Pixel 5; no hay asserts de overflow, dark toggle, FOUC ni tablet/iPad |

## Matriz de pantalla × viewport (capturas)

| Pantalla | 360 | 390 | 768 | 1280 |
|---|---|---|---|---|
| Login | usable, `min-h-screen` | usable, `min-h-screen` | bien | bien |
| Mesas | tarjetas 1 col, **Nav desborda** | ídem | 2–3 col | 4 col |
| Orden | apilado, botones táctiles pequeños | ídem | resumen lejos (falta md) | bien |
| Historial | filtros wrap, targets 28–32 | ídem | 2 col | bien |
| Corte | bien pero date `w-44` | ídem | 2 col | bien |
| Admin | tabs y tabla desbordan, inputs apretados | ídem | tablas muy anchas | ok |

## Roadmap inmediato (siguientes fases)

1. **U2:** arreglar P0.1/P0.2, tokens y base dark (spec-first en PDR).
2. **U3:** tema provider + toggle + persistencia + anti-FOUC.
3. **U4:** reflow Nav/Admin/Orden + tap targets + overflow.
4. **U5:** migrar todos los hardcoded a semánticos y accesibilidad.
5. **U6:** docs, tests E2E responsive/dark y cierre.

## Criterio de éxito de la fase siguiente

- `getComputedStyle(body).backgroundColor` oscuro real cuando `.dark` está activo.
- `document.documentElement.scrollWidth === innerWidth` en 360/390 px para
  `/tables`, `/admin`, `/report`, `/orders`.
- Toggle de tema con recarga persistente, sin FOUC.
- Sin `click({ force: true })` en E2E móvil de flujo completo.
