import { expect, test } from "@playwright/test";

test("pestaña de metricas carga KPIs y graficas", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@posbar.com");
  await page.getByLabel("Contraseña").fill("admin12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("/tables");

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

test("mesero no ve margenes en metricas", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("mesero@posbar.com");
  await page.getByLabel("Contraseña").fill("mesero12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("/tables");

  await page.goto("/report");
  await page.getByRole("button", { name: "Metricas" }).click();

  await expect(page.getByText("Metricas de ventas")).toBeVisible();
  await expect(page.getByText("Margen bruto")).not.toBeVisible();
  await expect(page.getByText("% margen")).not.toBeVisible();
});
