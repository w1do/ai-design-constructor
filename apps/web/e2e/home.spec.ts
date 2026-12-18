import { expect, test } from "@playwright/test";

test.describe("главная страница студии", () => {
  test("360: нет горизонтального скролла, видна нижняя навигация", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Нижняя навигация" })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
  });

  test("1440: нет горизонтального скролла, видны вкладки и экспорт", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Предпросмотр" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Экспортировать проект" })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
  });

  test("скриншоты 1672x941 и 360x800", async ({ page }) => {
    await page.setViewportSize({ width: 1672, height: 941 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
    await expect(page.getByRole("button", { name: /SaaS Modern/ })).toBeVisible();
    await page.waitForSelector('[aria-current="step"]');
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(600);
    await page.screenshot({ path: "docs/screenshots/home-1672x941.png" });

    await page.setViewportSize({ width: 360, height: 800 });
    await page.reload();
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
    await page.waitForSelector('[aria-current="step"]');
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(600);
    await page.screenshot({ path: "docs/screenshots/home-360x800.png" });
    await page.screenshot({ path: "docs/screenshots/home-360-full.png", fullPage: true });
  });
});
