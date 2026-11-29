import { expect, test } from "@playwright/test";

// Tema claro/oscuro: toggle en el Nav + persistencia tras recargar.
// Solo desktop: en el proyecto movil el Nav todavia desborda (fase U4).

test("toggle de tema persiste despues de recargar", async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "solo proyecto desktop");

  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@posbar.com");
  await page.getByLabel("Password").fill("admin12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");

  // Activar oscuro
  await page.getByRole("button", { name: /cambiar a modo oscuro/i }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  const stored = await page.evaluate(() =>
    window.localStorage.getItem("posbar-theme"),
  );
  expect(stored).toContain('"theme":"dark"');

  // Persistencia tras recargar
  await page.reload({ waitUntil: "networkidle" });
  await expect(page.locator("html")).toHaveClass(/dark/);
  await expect(
    page.getByRole("button", { name: /cambiar a modo claro/i }),
  ).toBeVisible();

  // Volver a claro y verificar
  await page.getByRole("button", { name: /cambiar a modo claro/i }).click();
  await expect(page.locator("html")).not.toHaveClass(/dark/);
  await page.reload({ waitUntil: "networkidle" });
  await expect(page.locator("html")).not.toHaveClass(/dark/);
});
