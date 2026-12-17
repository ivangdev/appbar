import { expect, test, type Page } from "@playwright/test";

// Corte manual del dia operativo: cerrar desde la UI con una mesa pendiente,
// verificar que no suma al corte cerrado y que su pago cae en el dia siguiente,
// y reabrir desde la UI (admin). Deja siempre el dia abierto al terminar.

test.use({ storageState: "e2e/.auth/admin.json" });

type DailyReport = {
  date: string;
  total: number;
  closed_at: string | null;
  pending_orders: { table_number: number; amount_due: number }[];
};

async function daily(page: Page, date?: string): Promise<DailyReport> {
  const response = await page.request.get(
    date ? `/api/v1/reports/daily?date=${date}` : "/api/v1/reports/daily",
  );
  expect(response.ok()).toBeTruthy();
  return (await response.json()) as DailyReport;
}

/** Si quedo un cierre manual (de una corrida previa fallida), lo reabre. */
async function ensureDayOpen(page: Page): Promise<void> {
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const report = await daily(page);
    if (!report.closed_at) return;
    const reopened = await page.request.post(
      `/api/v1/reports/business-day/${report.date}/reopen`,
    );
    expect(reopened.status()).toBe(204);
  }
}

function nextDate(iso: string): string {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

async function freeTableNumber(page: Page): Promise<number> {
  const response = await page.request.get("/api/v1/tables");
  expect(response.ok()).toBeTruthy();
  const tables = (await response.json()) as { table_number: number }[];
  const used = new Set(tables.map((t) => t.table_number));
  for (let number = 1; number <= 999; number += 1) {
    if (!used.has(number)) return number;
  }
  throw new Error("no hay numeros de mesa libres (1..999)");
}

test("corte manual: pendientes no suman y se puede reabrir", async ({
  page,
}) => {
  await ensureDayOpen(page);
  try {
    const unique = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
    const category = await (
      await page.request.post("/api/v1/categories", {
        data: { name: `Corte Cat ${unique}` },
      })
    ).json();
    const product = await (
      await page.request.post("/api/v1/products", {
        data: {
          name: `Corte Prod ${unique}`,
          category_id: category.id,
          price: 5000,
        },
      })
    ).json();
    const table = await (
      await page.request.post("/api/v1/tables", {
        data: { table_number: await freeTableNumber(page) },
      })
    ).json();
    const order = await (
      await page.request.post("/api/v1/orders", {
        data: { table_id: table.id },
      })
    ).json();
    const item = await page.request.post(`/api/v1/orders/${order.id}/items`, {
      data: { product_id: product.id, quantity: 1 },
    });
    expect(item.ok()).toBeTruthy();

    await page.goto("/report");
    await expect(page.getByText("Dia operativo")).toBeVisible();

    const closeButton = page.getByRole("button", {
      name: "Cerrar el dia",
      exact: true,
    });
    await expect(closeButton).toBeVisible();
    await closeButton.click();

    const dialog = page.getByRole("dialog");
    await expect(dialog).toContainText("Mesas pendientes");
    await expect(dialog).toContainText(`Mesa ${table.table_number}`);
    await expect(dialog).toContainText(/5\.000/);
    await dialog
      .getByRole("button", { name: "Cerrar el dia", exact: true })
      .click();

    await expect(dialog).toBeHidden();
    await expect(page.getByText(/cerrado manual/i)).toBeVisible();
    await expect(
      page.getByText("Mesas pendientes (no suman al corte)"),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Reabrir dia" }),
    ).toBeVisible();

    const closed = await daily(page);
    expect(closed.closed_at).toBeTruthy();
    const closedTotal = closed.total;

    // Cobrar la mesa pendiente: no cambia el corte ya cerrado...
    const paid = await page.request.post(`/api/v1/orders/${order.id}/pay`, {
      data: { amount: 5000, method: "cash" },
    });
    expect(paid.ok()).toBeTruthy();
    const frozen = await daily(page, closed.date);
    expect(frozen.total).toBe(closedTotal);

    // ...y su venta cae en el dia operativo siguiente.
    const next = await daily(page, nextDate(closed.date));
    expect(next.total).toBeGreaterThanOrEqual(5000);

    // Reabrir desde la UI: el dia vuelve a estar abierto.
    await page.getByRole("button", { name: "Reabrir dia" }).click();
    await expect(page.getByText(/cerrado manual/i)).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: "Cerrar el dia", exact: true }),
    ).toBeVisible();
  } finally {
    await ensureDayOpen(page);
  }
});
