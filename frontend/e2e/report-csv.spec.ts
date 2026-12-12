import { expect, test } from "@playwright/test";

test.use({ storageState: "e2e/.auth/admin.json" });

test("exportar corte del dia a CSV", async ({ page }) => {
  await page.goto("/report");
  const exportButton = page.getByRole("button", { name: /exportar csv/i });
  await expect(exportButton).toBeEnabled();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    exportButton.click(),
  ]);
  expect(download.suggestedFilename()).toMatch(
    /^corte-\d{4}-\d{2}-\d{2}\.csv$/,
  );
});
