import { expect, test } from "@playwright/test";

test.use({ storageState: "e2e/.auth/admin.json" });

test("pestaña de metricas carga KPIs y graficas", async ({ page }) => {
  await page.goto("/report");
  await page.getByRole("button", { name: "Metricas" }).click();

  await expect(page.getByText("Metricas de ventas")).toBeVisible();
  await expect(page.getByText("Ventas netas")).toBeVisible();
  await expect(page.getByText("Ordenes pagadas")).toBeVisible();

  // Toggle a tabla y viceversa.
  await page.getByRole("button", { name: "Ver tabla" }).click();
  await expect(page.getByText("Ventas por dia").first()).toBeVisible();
  await page.getByRole("button", { name: "Ver graficas" }).click();
  await expect(page.locator(".recharts-surface").first()).toBeVisible();
});

test("metricas muestra estado vacio cuando no hay ventas", async ({ page }) => {
  await page.goto("/report");
  await page.getByRole("button", { name: "Metricas" }).click();
  // Rango futuro sin ventas: degrada a estado vacio, no a KPIs de margen falsos.
  // Completar "Hasta" primero para no enviar un rango invertido mientras se
  // actualiza "Desde" (TanStack Query refetch en cada cambio).
  await page.getByLabel("Hasta").fill("2030-01-31");
  await page.getByLabel("Desde").fill("2030-01-01");

  await expect(
    page.getByText("Aun no hay ventas registradas en este rango."),
  ).toBeVisible();
});

test.describe("como mesero", () => {
  test.use({ storageState: "e2e/.auth/waiter.json" });

  test("mesero no ve margenes en metricas", async ({ page }) => {
    await page.goto("/report");
    await page.getByRole("button", { name: "Metricas" }).click();

    await expect(page.getByText("Metricas de ventas")).toBeVisible();
    await expect(page.getByText("Margen bruto")).not.toBeVisible();
    await expect(page.getByText("% margen")).not.toBeVisible();
  });
});
