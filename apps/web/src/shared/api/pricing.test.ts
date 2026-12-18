import { beforeEach, describe, expect, it } from "vitest";
import { resetMockDb, setMockCheckoutFailure } from "@/shared/api/mocks/server";
import { mockIds } from "@/shared/api/mocks/seed";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { api } from "./endpoints";

describe("оплата тарифа через Platega", () => {
  beforeEach(() => {
    resetMockDb();
    useWorkspaceStore.setState({ activeWorkspaceId: mockIds.wsStudio });
  });

  it("ошибка оплаты не меняет тариф и лимиты", async () => {
    setMockCheckoutFailure(true);
    const before = await api.subscription();
    const payment = await api.checkout({ plan_code: "studio" });
    expect(payment.status).toBe("failed");
    expect(payment.payment_url).toBeNull();
    const after = await api.subscription();
    expect(after).toEqual(before);
    expect(after.plan).toBe("pro");
    const payments = await api.payments();
    expect(payments[0]?.status).toBe("failed");
  });

  it("успешный checkout отдаёт ссылку на оплату и не меняет тариф до подтверждения", async () => {
    const before = await api.subscription();
    const payment = await api.checkout({ plan_code: "studio" });
    expect(payment.status).toBe("pending");
    expect(payment.payment_url).toContain("/billing/success");
    const after = await api.subscription();
    expect(after.plan).toBe(before.plan);
    const payments = await api.payments();
    expect(payments[0]?.plan_code).toBe("studio");
  });
});
