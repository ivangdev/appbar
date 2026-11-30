import { expect, test, type Page } from "@playwright/test";

// F6: regresiones del hardening v1.6 que solo se pueden verificar con el stack
// completo (idempotencia de pagos y ciclo de mesa archivada/reutilizada).

const runId = Date.now().toString(36);

async function login(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");
}

/** Numero de mesa libre (el backend solo admite 1..999). */
async function freeTableNumber(page: Page): Promise<number> {
  const response = await page.request.get("/api/v1/tables");
  expect(response.ok()).toBeTruthy();
  const tables = (await response.json()) as { table_number: number }[];
  const used = new Set(tables.map((table) => table.table_number));
  for (let number = 1; number <= 999; number += 1) {
    if (!used.has(number)) return number;
  }
  throw new Error("no hay numeros de mesa libres (1..999)");
}

/** Crea un producto de prueba con precio conocido y devuelve su id y precio. */
async function createTestProduct(page: Page) {
  const unique = `${runId}-${Math.random().toString(36).slice(2, 8)}`;
  const category = await page.request.post("/api/v1/categories", {
    data: { name: `V16 Cat ${unique}` },
  });
  expect(category.ok()).toBeTruthy();
  const categoryId = (await category.json()).id as string;

  const product = await page.request.post("/api/v1/products", {
    data: { name: `V16 Prod ${unique}`, category_id: categoryId, price: 5000 },
  });
  expect(product.ok()).toBeTruthy();
  const body = await product.json();
  return { id: body.id as string, price: body.price as number };
}

/** Abre una orden con una unidad de producto listo para cobrar. */
async function createPayableOrder(page: Page, productId: string) {
  const number = await freeTableNumber(page);
  const tableRes = await page.request.post("/api/v1/tables", {
    data: { table_number: number },
  });
  expect(tableRes.ok()).toBeTruthy();
  const table = await tableRes.json();

  const orderRes = await page.request.post("/api/v1/orders", {
    data: { table_id: table.id },
  });
  expect(orderRes.ok()).toBeTruthy();
  const order = await orderRes.json();

  const itemRes = await page.request.post(`/api/v1/orders/${order.id}/items`, {
    data: { product_id: productId, quantity: 1 },
  });
  expect(itemRes.ok()).toBeTruthy();

  return { table, order };
}

test("pagar archiva la mesa y permite crear otra con el mismo numero", async ({
  page,
}) => {
  await login(page, "admin@boliranalosbros.com", "admin12345");
  const product = await createTestProduct(page);
  const { table, order } = await createPayableOrder(page, product.id);

  const paid = await page.request.post(`/api/v1/orders/${order.id}/pay`, {
    data: { amount: product.price, method: "cash" },
  });
  expect(paid.ok()).toBeTruthy();

  // La mesa pagada desaparece del tablero por defecto.
  const active = (await (
    await page.request.get("/api/v1/tables")
  ).json()) as { id: string }[];
  expect(active.some((t) => t.id === table.id)).toBeFalsy();

  // Sigue visible como archivada para el admin.
  const all = (await (
    await page.request.get("/api/v1/tables?include_inactive=true")
  ).json()) as { id: string; is_active: boolean }[];
  const archived = all.find((t) => t.id === table.id);
  expect(archived?.is_active).toBe(false);

  // El numero se puede reutilizar; la mesa nueva es otra y no tiene orden.
  const reused = await page.request.post("/api/v1/tables", {
    data: { table_number: table.table_number },
  });
  expect(reused.status()).toBe(201);
  const newTable = await reused.json();
  expect(newTable.id).not.toBe(table.id);
  expect(newTable.is_active).toBe(true);
  expect(newTable.table_number).toBe(table.table_number);

  const noOrder = await page.request.get(
    `/api/v1/orders?table_id=${newTable.id}`,
  );
  expect(noOrder.status()).toBe(404);
});

test("reintentar pago con la misma Idempotency-Key no duplica el cobro", async ({
  page,
}) => {
  await login(page, "admin@boliranalosbros.com", "admin12345");
  const product = await createTestProduct(page);
  const { order } = await createPayableOrder(page, product.id);
  const key = `e2e-${runId}-${Math.random().toString(36).slice(2, 8)}`;
  const payload = { amount: product.price, method: "cash" };

  const first = await page.request.post(`/api/v1/orders/${order.id}/pay`, {
    data: payload,
    headers: { "Idempotency-Key": key },
  });
  expect(first.ok()).toBeTruthy();
  const firstBody = await first.json();

  const second = await page.request.post(`/api/v1/orders/${order.id}/pay`, {
    data: payload,
    headers: { "Idempotency-Key": key },
  });
  expect(second.ok()).toBeTruthy();
  const secondBody = await second.json();

  expect(secondBody.payment.id).toBe(firstBody.payment.id);

  const history = (await (
    await page.request.get("/api/v1/orders/history")
  ).json()) as { id: string; payments: unknown[] }[];
  const paidOrder = history.find((o) => o.id === order.id);
  expect(paidOrder?.payments).toHaveLength(1);
});
