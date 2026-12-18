import { expect, test } from "@playwright/test";

test("скриншоты публичных страниц", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/login");
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "docs/screenshots/login-1440x900.png" });

  await page.goto("/pricing");
  await expect(page.getByRole("heading", { name: "Тарифы" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "docs/screenshots/pricing-1440x900.png" });

  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/pricing");
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "docs/screenshots/pricing-360x800.png" });
});
