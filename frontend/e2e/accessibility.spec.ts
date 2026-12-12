import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.use({ storageState: "e2e/.auth/admin.json" });

async function expectTargets(page: import("@playwright/test").Page) {
  const small = await page.evaluate(() => {
    const nodes = Array.from(
      document.querySelectorAll<HTMLElement>(
        'button, a[role="button"], [role="button"], input:not([type="hidden"]), select',
      ),
    );
    return nodes
      .filter((el) => {
        const style = window.getComputedStyle(el);
        if (
          style.display === "none" ||
          style.visibility === "hidden" ||
          style.pointerEvents === "none" ||
          el.hasAttribute("disabled")
        ) {
          return false;
        }
        const rect = el.getBoundingClientRect();
        return (
          rect.width > 0 &&
          rect.height > 0 &&
          (rect.height < 44 || rect.width < 44)
        );
      })
      .map((el) => {
        const rect = el.getBoundingClientRect();
        return {
          tag: el.tagName.toLowerCase(),
          name:
            el.getAttribute("aria-label") ??
            el.getAttribute("placeholder") ??
            el.textContent?.trim().slice(0, 40),
          width: Math.round(rect.width),
          height: Math.round(rect.height),
        };
      });
  });
  expect(small).toEqual([]);
}

async function expectNoSeriousAxeViolations(
  page: import("@playwright/test").Page,
) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const serious = results.violations.filter((v) =>
    ["critical", "serious"].includes(v.impact ?? ""),
  );
  expect(serious).toEqual([]);
}

test("vista de login cumple targets 44px y axe AA", async ({ page }) => {
  await page.goto("/login");
  await expectTargets(page);
  await expectNoSeriousAxeViolations(page);
});

test("vista de mesas cumple targets 44px y axe AA", async ({ page }) => {
  await page.goto("/tables");
  await page.waitForLoadState("networkidle");
  await expectTargets(page);
  await expectNoSeriousAxeViolations(page);
});

test("vista de historial cumple targets 44px y axe AA", async ({ page }) => {
  await page.goto("/orders");
  await page.waitForLoadState("networkidle");
  await expectTargets(page);
  await expectNoSeriousAxeViolations(page);
});

test("vista de corte cumple targets 44px y axe AA", async ({ page }) => {
  await page.goto("/report");
  await page.waitForLoadState("networkidle");
  await expectTargets(page);
  await expectNoSeriousAxeViolations(page);
});

test("vista de admin cumple targets 44px y axe AA", async ({ page }) => {
  await page.goto("/admin");
  await page.waitForLoadState("networkidle");
  await expectTargets(page);
  await expectNoSeriousAxeViolations(page);
});
