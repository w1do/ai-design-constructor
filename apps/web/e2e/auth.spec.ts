import { expect, test } from "@playwright/test";

test.describe("авторизация", () => {
  test("выход закрывает маршруты приложения, вход возвращает в студию", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
    await page.getByRole("button", { name: /Денис/ }).click();
    await page.getByRole("menuitem", { name: "Выйти" }).click();
    await expect(page).toHaveURL(/\/login$/);
    await page.getByRole("link", { name: /UI Forge/ }).click();
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Вход в UI Forge" })).toBeVisible();
    await page.waitForTimeout(500);
    await page.getByLabel("Почта").fill("denis@uiforge.ru");
    await page.getByLabel("Пароль").fill("correct-horse-battery");
    await page.getByRole("button", { name: "Войти" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
  });

  test("регистрация создаёт аккаунт и рабочее пространство", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/register");
    const email = `new-user-${Date.now()}@example.com`;
    await page.getByLabel("Имя").fill("Новый пользователь");
    await page.getByLabel("Почта").fill(email);
    await page.getByLabel("Пароль").fill("correct-horse-battery");
    await page.getByRole("button", { name: "Создать аккаунт" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
  });
});
