import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { resetMockDb } from "@/shared/api/mocks/server";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { PricingView } from "./PricingView";

function renderPricing() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <PricingView />
    </QueryClientProvider>,
  );
}

describe("PricingView", () => {
  beforeEach(() => {
    resetMockDb();
    useWorkspaceStore.setState({ activeWorkspaceId: "ws-studio" });
  });

  it("ошибка оплаты показывает сообщение и не меняет тариф", async () => {
    const user = userEvent.setup();
    renderPricing();
    const upgradeButtons = await screen.findAllByRole("button", { name: /Перейти на Studio/i });
    await user.click(upgradeButtons[0]);
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("checkbox"));
    await user.click(within(dialog).getByRole("button", { name: /Оплатить через Platega/i }));
    await within(dialog).findByText("Платёж не прошёл");
    expect(
      within(dialog).getByText(/Platega вернула ошибку\. Тариф и лимиты не изменились\./i),
    ).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Отмена" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    const proCard = screen.getByRole("heading", { name: "Pro" }).closest("article");
    expect(proCard).not.toBeNull();
    expect(
      within(proCard as HTMLElement).getByRole("button", { name: "Текущий тариф" }),
    ).toBeDisabled();
    const studioCard = screen.getByRole("heading", { name: "Studio" }).closest("article");
    expect(studioCard).not.toBeNull();
    expect(
      within(studioCard as HTMLElement).getByRole("button", { name: /Перейти на Studio/i }),
    ).toBeEnabled();
  });
});
