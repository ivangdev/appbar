import { expect, test as setup } from "@playwright/test";

/**
 * Proyecto `setup`: inicia sesión una sola vez por rol y guarda el estado
 * (cookie HttpOnly + localStorage) para que los tests lo reutilicen con
 * `test.use({ storageState })` en vez de repetir el login.
 */
const ADMIN = { email: "admin@boliranalosbros.com", password: "admin12345" };
const WAITER = { email: "mesero@ejemplo.com", password: "mesero12345" };

async function login(
  page: import("@playwright/test").Page,
  cred: { email: string; password: string },
  file: string,
) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(cred.email);
  await page.getByLabel("Contraseña").fill(cred.password);
  await page.getByRole("button", { name: /ingresar/i }).click();
  await page.waitForURL("**/tables");
  await expect(
    page.getByRole("button", { name: /salir|abrir menu/i }).first(),
  ).toBeVisible();
  await page.context().storageState({ path: file });
}

setup("autenticar admin", async ({ page }) => {
  await login(page, ADMIN, "e2e/.auth/admin.json");
});

setup("autenticar mesero", async ({ page }) => {
  await login(page, WAITER, "e2e/.auth/waiter.json");
});
