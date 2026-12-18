import { beforeEach, describe, expect, it } from "vitest";
import { getMockDb, resetMockDb } from "@/shared/api/mocks/server";
import { mockIds } from "@/shared/api/mocks/seed";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { api } from "./endpoints";

describe("переключение рабочего пространства", () => {
  beforeEach(() => {
    resetMockDb();
    useWorkspaceStore.setState({ activeWorkspaceId: mockIds.wsStudio });
  });

  it("возвращает проекты только активного workspace", async () => {
    const studioProjects = await api.projects();
    expect(studioProjects.length).toBeGreaterThan(0);
    expect(studioProjects.every((project) => project.workspace_id === mockIds.wsStudio)).toBe(true);
    useWorkspaceStore.setState({ activeWorkspaceId: mockIds.wsPersonal });
    const personalProjects = await api.projects();
    expect(personalProjects.map((project) => project.workspace_id)).toEqual([mockIds.wsPersonal]);
    expect(personalProjects[0]?.name).toBe("Портфолио Дениса");
  });

  it("после переключения отдаёт тариф и лимиты нового workspace", async () => {
    const studio = await api.subscription();
    expect(studio.plan).toBe("pro");
    useWorkspaceStore.setState({ activeWorkspaceId: mockIds.wsPersonal });
    const personal = await api.subscription();
    expect(personal.plan).toBe("free");
  });

  it("запрещает читать чужой workspace", async () => {
    getMockDb().currentUserId = "99999999-9999-4999-8999-999999999999";
    await expect(api.subscription()).rejects.toMatchObject({ code: "not_found" });
    await expect(api.projects()).rejects.toMatchObject({ code: "not_found" });
  });

  it("отклоняет некорректный идентификатор workspace", async () => {
    useWorkspaceStore.setState({ activeWorkspaceId: "not-a-uuid" });
    await expect(api.projects()).rejects.toMatchObject({ code: "validation_failed" });
  });

  it("без выбранного workspace требует заголовок", async () => {
    useWorkspaceStore.setState({ activeWorkspaceId: null });
    await expect(api.projects()).rejects.toMatchObject({ code: "workspace_required" });
  });
});
