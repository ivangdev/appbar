import { expect, test } from "@playwright/test";

test.use({ storageState: "e2e/.auth/admin.json" });

// Responsive: el Nav colapsa en movil y las pantallas clave no generan
// scroll horizontal ni requieren force click.

test("navegacion movil usa menu drawer", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "mobile", "solo proyecto movil");

  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@boliranalosbros.com");
  await page.getByLabel("Contraseña").fill("admin12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");

  // El link de Admin no debe ser visible directamente.
  await expect(
    page.getByRole("link", { name: "Admin", exact: true }),
  ).not.toBeVisible();

  // Abrir menu y navegar a Admin.
  await page.getByRole("button", { name: /abrir menu/i }).click();
  await page.getByRole("link", { name: "Admin", exact: true }).click();
  await page.waitForURL("**/admin");

  // Las pestanas deben ser scrollables horizontalmente sin desbordar la pagina.
  const tabs = page
    .locator("button")
    .filter({ hasText: /^(Categorias|Productos|Inventario|Mesas|Usuarios)$/ });
  await expect(tabs.first()).toBeVisible();

  // Verificar que no hay scroll horizontal en la pagina.
  const bodyScrollWidth = await page.evaluate(() => document.body.scrollWidth);
  const viewportWidth = await page.evaluate(() => window.innerWidth);
  expect(bodyScrollWidth).toBeLessThanOrEqual(viewportWidth + 1);
});

test("admin productos permite scroll horizontal en tabla", async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== "mobile", "solo proyecto movil");

  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@boliranalosbros.com");
  await page.getByLabel("Contraseña").fill("admin12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");

  await page.goto("/admin");
  await page.getByRole("button", { name: "Productos" }).click();
  await expect(page.getByText("Nombre")).toBeVisible();

  const tableWrapper = page
    .locator("div.overflow-x-auto")
    .filter({ has: page.locator("th", { hasText: "SKU" }) });
  await expect(tableWrapper).toBeVisible();

  // La tabla es mas ancha que su contenedor, por tanto hay scroll horizontal local.
  const wrapperWidth = await tableWrapper.evaluate((el) => el.clientWidth);
  const tableWidth = await tableWrapper
    .locator("table")
    .evaluate((el) => el.scrollWidth);
  expect(tableWidth).toBeGreaterThan(wrapperWidth);
});

test("orden en mesa tiene botones de cantidad clickeables sin force", async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== "mobile", "solo proyecto movil");

  const runId = Date.now().toString(36);
  const categoryName = `Resp ${runId}`;
  const productName = `Prod ${runId}`;

  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@boliranalosbros.com");
  await page.getByLabel("Contraseña").fill("admin12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");

  // Numero de mesa libre (autenticado).
  const tablesRes = await page.request.get("/api/v1/tables");
  const tables = (await tablesRes.json()) as { table_number: number }[];
  const used = new Set(tables.map((t) => t.table_number));
  let tableNumber = 1;
  while (tableNumber <= 999 && used.has(tableNumber)) tableNumber += 1;
  if (tableNumber > 999) throw new Error("no hay numeros de mesa libres");

  // Crear categoria, producto y mesa via UI (admin).
  await page.goto("/admin");
  await page.getByPlaceholder("Nombre").first().fill(categoryName);
  await page.getByRole("button", { name: "Agregar" }).first().click();
  await expect(page.getByText(categoryName)).toBeVisible();

  await page.getByRole("button", { name: "Productos" }).click();
  await page.getByPlaceholder("Nombre").fill(productName);
  await page
    .getByRole("combobox")
    .first()
    .selectOption({ label: categoryName });
  await page.getByPlaceholder("Precio").fill("5000");
  await page.getByRole("button", { name: "Agregar" }).click();
  await expect(page.getByText(productName)).toBeVisible();

  await page.getByRole("button", { name: "Mesas" }).click();
  await page.getByPlaceholder("Numero").fill(String(tableNumber));
  await page.getByRole("button", { name: "Agregar" }).click();
  await expect(
    page.getByText(new RegExp(`^Mesa ${tableNumber}\\b`)),
  ).toBeVisible();

  // Abrir orden y agregar item.
  await page.goto("/tables");
  await page
    .getByRole("link")
    .filter({ has: page.getByText(`Mesa ${tableNumber}`, { exact: true }) })
    .click();
  await page.getByRole("button", { name: "Abrir orden" }).click();

  const productSelect = page.getByLabel("Producto");
  const optionValue = await productSelect
    .locator("option", { hasText: productName })
    .getAttribute("value");
  expect(optionValue).toBeTruthy();
  await productSelect.selectOption(optionValue as string);
  await page.getByRole("button", { name: "Agregar" }).last().click();
  await expect(page.getByText(productName).first()).toBeVisible();

  // Boton + debe ser clickeable sin force y con tap target >= 44px.
  const plusButton = page
    .getByRole("button", { name: "Agregar una unidad" })
    .first();
  await expect(plusButton).toBeVisible();
  const box = await plusButton.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.height).toBeGreaterThanOrEqual(44);
  expect(box!.width).toBeGreaterThanOrEqual(44);
});
