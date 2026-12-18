import { expect, test, type Page } from "@playwright/test";

const projectId = "a1111111-1111-4111-8111-111111111111";

const routes = [
  "/",
  "/projects",
  `/projects/${projectId}`,
  "/ui-kit",
  "/templates",
  "/agents",
  "/settings",
  "/settings/workspace",
  "/pricing",
  "/billing/success",
  "/billing/failed",
  "/login",
  "/register",
];

async function expectNoOverflow(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}

test.describe("маршруты приложения", () => {
  for (const path of routes) {
    test(`1440: ${path} открывается без ошибок и переполнения`, async ({ page }) => {
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(error.message));
      await page.setViewportSize({ width: 1440, height: 900 });
      const response = await page.goto(path);
      expect(response?.status()).toBe(200);
      await page.waitForLoadState("networkidle");
      await expectNoOverflow(page);
      expect(errors).toEqual([]);
    });
  }

  test("360: все маршруты без горизонтального скролла", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    for (const path of routes) {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      await expectNoOverflow(page);
    }
  });
});

test.describe("сценарии студии", () => {
  test("редактор токенов отклоняет некорректный цвет и применяет корректный", async ({ page }) => {
    await page.setViewportSize({ width: 1672, height: 941 });
    await page.goto("/");
    await page.getByRole("tab", { name: "Редактор" }).click();
    const field = page.locator("#token-dark-primary");
    await expect(field).toBeVisible();
    await field.fill("#zzzzzz");
    await field.press("Enter");
    await expect(page.getByText(/Недопустимое значение/i).first()).toBeVisible();
    await field.fill("#000000");
    await field.press("Enter");
    await expect(field).toHaveValue("#000000");
    await page.getByRole("tab", { name: "Дизайн-система" }).click();
    await expect(page.getByText('"primary": "#000000"')).toBeVisible();
  });

  test("экспорт собирает пакет и показывает скачивание", async ({ page }) => {
    await page.setViewportSize({ width: 1672, height: 941 });
    await page.goto("/");
    const button = page.getByRole("button", { name: "Экспортировать проект" });
    await expect(button).toBeEnabled();
    await button.click();
    await expect(page.getByText("Проект успешно экспортирован!")).toBeVisible();
    await expect(page.getByRole("button", { name: "Скачать проект" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Открыть в IDE" })).toBeVisible();
  });

  test("командная палитра открывается по Ctrl+K и находит раздел", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Создайте свой UI Kit" })).toBeVisible();
    await page.keyboard.press("Control+k");
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByPlaceholder("Название проекта или раздела…").fill("Настройки");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/settings$/);
  });

  test("переключение workspace меняет проекты команды", async ({ page }) => {
    await page.goto("/projects");
    await expect(page.getByRole("heading", { name: "Магазин керамики" })).toBeVisible();
    await page.getByRole("button", { name: /Денис/ }).click();
    await page.getByRole("menuitem", { name: /Личное пространство/ }).click();
    await expect(page.getByText("Рабочее пространство переключено")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Портфолио Дениса" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Магазин керамики" })).toHaveCount(0);
  });

  test("приглашение участника появляется в списке приглашений", async ({ page }) => {
    await page.goto("/settings/workspace");
    await page.getByRole("button", { name: "Пригласить" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Почта").fill("new@studio.ru");
    await dialog.getByRole("button", { name: "Отправить приглашение" }).click();
    await expect(page.locator("#main").getByText("new@studio.ru")).toBeVisible();
  });
});
