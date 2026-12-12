import { expect, test } from "@playwright/test";

test("el login muestra el logo de la marca con texto alternativo", async ({
  page,
}) => {
  await page.goto("/login");
  const logo = page.getByRole("img", { name: "Bolirana Los Bros" });
  await expect(logo).toBeVisible();
  await expect(logo).toHaveAttribute("src", /logo\.svg/);
});
