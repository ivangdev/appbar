import { expect, test, type Page } from "@playwright/test";

// v1.7: gestion de mesas desde /tables por admin y mesero, contrato REST y WS.
// Requiere el stack levantado (ver playwright.config.ts).

const runId = Date.now().toString(36);
const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:3000";
const WAITER = { email: "mesero@ejemplo.com", password: "mesero12345" };
const ADMIN = { email: "admin@boliranalosbros.com", password: "admin12345" };

type Table = {
  id: string;
  table_number: number;
  label: string | null;
  is_active: boolean;
};

async function login(page: Page, cred: { email: string; password: string }) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(cred.email);
  await page.getByLabel("Contraseña").fill(cred.password);
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");
}

async function freeTableNumber(page: Page): Promise<number> {
  const tables = await allTables(page);
  const used = new Set(tables.map((t) => t.table_number));
  for (let number = 1; number <= 999; number += 1) {
    // Se evitan tambien los numeros archivados: asi cada corrida es aislada
    // y no hay botones "Reutilizar mesa N" duplicados de pruebas anteriores.
    if (!used.has(number)) return number;
  }
  throw new Error("no hay numeros de mesa libres (1..999)");
}

async function allTables(page: Page): Promise<Table[]> {
  const response = await page.request.get(
    "/api/v1/tables?include_inactive=true",
  );
  expect(response.ok()).toBeTruthy();
  return (await response.json()) as Table[];
}

async function closeTable(page: Page, id: string): Promise<void> {
  // Archivar es idempotente y no pide confirmacion; sirve de limpieza.
  await page.request.post(`/api/v1/tables/${id}/archive`);
}

test("mesero crea y etiqueta una mesa desde /tables", async ({ page }) => {
  await login(page, WAITER);
  const number = await freeTableNumber(page);
  const label = `V17 etiqueta ${runId}`;
  const label2 = `V17 editada ${runId}`;

  await page.getByRole("button", { name: "Nueva mesa" }).click();
  await page.getByLabel("Número de mesa").fill(String(number));
  await page.getByLabel("Etiqueta de la mesa").fill(label);
  await page.getByRole("button", { name: "Crear mesa" }).click();
  await expect(page.getByText(label)).toBeVisible();

  await page.getByRole("button", { name: `Editar mesa ${number}` }).click();
  await page.getByLabel("Etiqueta de la mesa").fill(label2);
  await page.getByRole("button", { name: "Guardar" }).click();
  await expect(page.getByText(label2)).toBeVisible();

  const created = (await allTables(page)).find(
    (t) => t.table_number === number && t.is_active,
  );
  expect(created?.label).toBe(label2);
  await closeTable(page, created!.id);
});

test("mesero cierra una mesa libre y la reutiliza desde Archivadas", async ({
  page,
}) => {
  await login(page, WAITER);
  const number = await freeTableNumber(page);
  const label = `V17 cerrar ${runId}`;

  await page.getByRole("button", { name: "Nueva mesa" }).click();
  await page.getByLabel("Número de mesa").fill(String(number));
  await page.getByLabel("Etiqueta de la mesa").fill(label);
  await page.getByRole("button", { name: "Crear mesa" }).click();
  await expect(page.getByText(label)).toBeVisible();

  // Cerrar es directo: no pide confirmacion (accion reversible).
  await page.getByRole("button", { name: `Cerrar mesa ${number}` }).click();
  await expect(page.getByText(label)).toHaveCount(0);

  await page.getByRole("button", { name: "Archivadas" }).click();
  await expect(page.getByText(label)).toBeVisible();
  await expect(page.getByRole("button", { name: "Activas" })).toBeVisible();

  await page.getByRole("button", { name: `Reutilizar mesa ${number}` }).click();
  await expect(page.getByLabel("Número de mesa")).toHaveValue(String(number));
  await page.getByRole("button", { name: "Crear mesa" }).click();
  await page.getByRole("button", { name: "Activas" }).click();
  // La mesa reutilizada es nueva: no hereda la etiqueta de la archivada.
  await expect(page.getByText(label)).toHaveCount(0);

  const reused = (await allTables(page)).find(
    (t) => t.table_number === number && t.is_active,
  );
  expect(reused).toBeDefined();
  await closeTable(page, reused!.id);
});

test("Cerrar no se ofrece en mesas ocupadas", async ({ page }) => {
  await login(page, WAITER);
  const number = await freeTableNumber(page);
  const created = await (
    await page.request.post("/api/v1/tables", {
      data: { table_number: number },
    })
  ).json();

  const order = await (
    await page.request.post("/api/v1/orders", {
      data: { table_id: created.id },
    })
  ).json();
  expect(order.status).toBe("open");

  await page.reload();
  await page.waitForLoadState("networkidle");
  const closeButton = page.getByRole("button", {
    name: `Cerrar mesa ${number}`,
  });
  await expect(closeButton).toBeDisabled();

  // Cancelar la orden para dejar la mesa libre y poder limpiar.
  await page.request.post(`/api/v1/orders/${order.id}/cancel`);
  await closeTable(page, created.id);
});

test("DELETE de mesa: 403 para mesero, 204 para admin", async ({
  page,
  browser,
}) => {
  await login(page, WAITER);
  const number = await freeTableNumber(page);
  const created = await (
    await page.request.post("/api/v1/tables", {
      data: { table_number: number },
    })
  ).json();

  const denied = await page.request.delete(`/api/v1/tables/${created.id}`);
  expect(denied.status()).toBe(403);

  const adminCtx = await browser.newContext({ baseURL });
  const adminLogin = await adminCtx.request.post("/api/v1/auth/token", {
    data: ADMIN,
  });
  expect(adminLogin.ok()).toBeTruthy();
  const deleted = await adminCtx.request.delete(`/api/v1/tables/${created.id}`);
  expect(deleted.status()).toBe(204);
  await adminCtx.close();
});

test("controles nuevos del tablero tienen targets de al menos 44 px", async ({
  page,
}) => {
  await login(page, WAITER);
  const number = await freeTableNumber(page);
  const created = await (
    await page.request.post("/api/v1/tables", {
      data: { table_number: number },
    })
  ).json();
  await page.reload();
  await page.waitForLoadState("networkidle");

  for (const name of [
    "Nueva mesa",
    "Activas",
    "Archivadas",
    `Cerrar mesa ${number}`,
    `Editar mesa ${number}`,
  ]) {
    const box = await page.getByRole("button", { name }).boundingBox();
    expect(box, `boton "${name}" no visible`).not.toBeNull();
    expect(box!.height, `alto de "${name}"`).toBeGreaterThanOrEqual(44);
  }
  await closeTable(page, created.id);
});

test("crear y cerrar en una sesion se ve en otra sin recargar (WS)", async ({
  browser,
}) => {
  const ctxA = await browser.newContext({ baseURL });
  const ctxB = await browser.newContext({ baseURL });
  // Marca cuando el WebSocket del tablero abre: sincroniza sin sleeps fijos.
  await ctxB.addInitScript(() => {
    const Orig = window.WebSocket;
    window.WebSocket = class extends Orig {
      constructor(...args: ConstructorParameters<typeof WebSocket>) {
        super(...args);
        this.addEventListener("open", () => {
          (window as unknown as { __blbWsOpen?: number }).__blbWsOpen =
            ((window as unknown as { __blbWsOpen?: number }).__blbWsOpen ??
              0) + 1;
        });
      }
    };
  });
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();
  await login(a, WAITER);
  await login(b, WAITER);
  // El socket de B debe estar conectado antes de que A emita eventos.
  await b.waitForFunction(
    () => ((window as unknown as { __blbWsOpen?: number }).__blbWsOpen ?? 0) > 0,
  );

  const number = await freeTableNumber(a);
  const label = `V17 ws ${runId}`;

  await a.getByRole("button", { name: "Nueva mesa" }).click();
  await a.getByLabel("Número de mesa").fill(String(number));
  await a.getByLabel("Etiqueta de la mesa").fill(label);
  await a.getByRole("button", { name: "Crear mesa" }).click();

  // table_created -> la otra sesión lo ve sin recargar.
  await expect(b.getByText(label)).toBeVisible({ timeout: 10_000 });

  await a.getByRole("button", { name: `Cerrar mesa ${number}` }).click();

  // table_archived -> desaparece del tablero de la otra sesión.
  await expect(b.getByText(label)).toHaveCount(0, { timeout: 10_000 });

  // El numero es unico en toda la BD para esta corrida: no hay ambiguedad.
  const archived = (await allTables(a)).find(
    (t) => t.table_number === number && !t.is_active,
  );
  expect(archived?.label).toBe(label);

  await ctxA.close();
  await ctxB.close();
});
