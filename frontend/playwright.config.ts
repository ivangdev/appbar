import { defineConfig, devices } from "@playwright/test";

// Tests end-to-end. Requieren el stack levantado (frontend + backend + db):
//   docker compose -f infra/docker-compose.yml up --build
//   npx playwright install   # una sola vez (descarga navegadores)
//   npm run e2e
export default defineConfig({
  testDir: "./e2e",
  // Los tests comparten la BD y crean mesas (numero unico 1..999): se ejecutan
  // en serie para que no compitan por el mismo numero.
  fullyParallel: false,
  workers: 1,
  // Reintentos solo en CI para tolerar flakiness de infraestructura; los flakes
  // se vigilan aparte con el workflow programado (--fail-on-flaky-tests).
  retries: process.env.CI ? 2 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "on-first-retry",
  },
  // El POS se usa en tabletas/celulares: ademas del escritorio se valida un
  // viewport movil (el tablero de mesas es la vista mas sensible).
  projects: [
    // Guarda una sesion por rol (admin/mesero) para reutilizarla en los tests.
    { name: "setup", testMatch: /auth\.setup\.ts/ },
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
      dependencies: ["setup"],
    },
    {
      name: "mobile",
      use: { ...devices["Pixel 5"] },
      dependencies: ["setup"],
    },
  ],
});
