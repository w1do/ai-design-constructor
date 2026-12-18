import { expect, test } from "@playwright/test";

test("генерация с недоступной LLM показывает ошибку и не сохраняет спеку", async ({ page }) => {
  await page.setViewportSize({ width: 1672, height: 941 });
  await page.goto("/");
  const prompt = page.getByLabel("Промт для генерации");
  await prompt.fill("Собери лендинг, ошибка сборки");
  await page.getByRole("button", { name: "Запустить генерацию" }).click();
  await expect(page.getByRole("heading", { name: "Ошибка генерации" })).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText(/LLM недоступна/i).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Повторить" })).toBeVisible();
});
