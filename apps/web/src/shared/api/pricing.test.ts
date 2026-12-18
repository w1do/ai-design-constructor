import { beforeEach, describe, expect, it } from "vitest";
import { resetMockDb } from "@/shared/api/mocks/server";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { api } from "./endpoints";

describe("оплата тарифа через Platega", () => {
  beforeEach(() => {
    resetMockDb();
    useWorkspaceStore.setState({ activeWorkspaceId: "ws-studio" });
  });

  it("ошибка оплаты не меняет тариф и лимиты", async () => {
    const before = await api.subscription("ws-studio");
    await expect(
      api.checkout("ws-studio", { plan: "studio", period: "month", simulateFailure: true }),
    ).rejects.toMatchObject({ code: "payment_failed" });
    const after = await api.subscription("ws-studio");
    expect(after).toEqual(before);
    expect(after.plan).toBe("pro");
    const workspaces = await api.workspaces();
    expect(workspaces.find((workspace) => workspace.id === "ws-studio")?.plan).toBe("pro");
  });

  it("успешная оплата обновляет тариф, период и workspace", async () => {
    const result = await api.checkout("ws-studio", { plan: "studio", period: "year" });
    expect(result.subscription.plan).toBe("studio");
    expect(result.subscription.period).toBe("year");
    const workspaces = await api.workspaces();
    expect(workspaces.find((workspace) => workspace.id === "ws-studio")?.plan).toBe("studio");
  });
});
