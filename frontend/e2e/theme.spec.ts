import { expect, test } from "@playwright/test";

test.use({ storageState: "e2e/.auth/admin.json" });

// Tema claro/oscuro: toggle en el Nav + persistencia tras recargar.

test("toggle de tema persiste despues de recargar", async ({
  page,
}, testInfo) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@boliranalosbros.com");
  await page.getByLabel("Contraseña").fill("admin12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");
  await page.waitForLoadState("networkidle");

  const isMobile = testInfo.project.name === "mobile";
  if (isMobile) {
    await page.getByRole("button", { name: /abrir menu/i }).click();
  }

  // Activar oscuro
  await page.getByRole("button", { name: /cambiar a modo oscuro/i }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  const stored = await page.evaluate(() =>
    window.localStorage.getItem("blb-theme"),
  );
  expect(stored).toContain('"theme":"dark"');

  // Persistencia tras recargar
  await page.reload({ waitUntil: "networkidle" });
  await expect(page.locator("html")).toHaveClass(/dark/);

  // Volver a claro y verificar
  if (isMobile) {
    await page.getByRole("button", { name: /abrir menu/i }).click();
  }
  await page.getByRole("button", { name: /cambiar a modo claro/i }).click();
  await expect(page.locator("html")).not.toHaveClass(/dark/);
  await page.reload({ waitUntil: "networkidle" });
  await expect(page.locator("html")).not.toHaveClass(/dark/);
});
