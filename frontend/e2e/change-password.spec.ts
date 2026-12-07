import { expect, test } from "@playwright/test";

test.use({ storageState: "e2e/.auth/admin.json" });

/**
 * Cambio de contraseña desde la UI.
 * No modifica la password del admin: solo comprueba el flujo de validación
 * (el caso feliz de persistencia está cubierto por los tests del backend).
 */
test("cambiar contraseña: dialogo accesible y valida la password actual", async ({
  page,
}) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@boliranalosbros.com");
  await page.getByLabel("Contraseña").fill("admin12345");
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");

  await page.getByRole("button", { name: "Cambiar contraseña" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();

  await page.getByLabel("Contraseña actual").fill("incorrecta123");
  await page
    .getByLabel("Nueva contraseña", { exact: true })
    .fill("nuevaClave123");
  await page.getByLabel("Confirmar nueva contraseña").fill("nuevaClave123");
  await page.getByRole("button", { name: "Guardar" }).click();

  await expect(page.getByRole("dialog").getByRole("alert")).toContainText(
    /incorrecta/i,
  );
});
