import { beforeEach, describe, expect, it } from "vitest";
import { resetMockDb } from "@/shared/api/mocks/server";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { api } from "./endpoints";

describe("переключение рабочего пространства", () => {
  beforeEach(() => {
    resetMockDb();
    useWorkspaceStore.setState({ activeWorkspaceId: "ws-studio" });
  });

  it("возвращает проекты только активного workspace", async () => {
    const studioProjects = await api.projects();
    expect(studioProjects.length).toBeGreaterThan(0);
    expect(studioProjects.every((project) => project.workspaceId === "ws-studio")).toBe(true);
    useWorkspaceStore.setState({ activeWorkspaceId: "ws-personal" });
    const personalProjects = await api.projects();
    expect(personalProjects.map((project) => project.workspaceId)).toEqual(["ws-personal"]);
    expect(personalProjects[0]?.name).toBe("Портфолио Дениса");
  });

  it("после переключения отдаёт тариф и лимиты нового workspace", async () => {
    const studio = await api.subscription("ws-studio");
    expect(studio.plan).toBe("pro");
    useWorkspaceStore.setState({ activeWorkspaceId: "ws-personal" });
    const personal = await api.subscription("ws-personal");
    expect(personal.plan).toBe("free");
  });

  it("запрещает читать чужой workspace", async () => {
    useWorkspaceStore.setState({ activeWorkspaceId: "ws-personal" });
    await expect(api.subscription("ws-studio")).rejects.toMatchObject({ code: "forbidden" });
  });

  it("без выбранного workspace требует заголовок", async () => {
    useWorkspaceStore.setState({ activeWorkspaceId: null });
    await expect(api.projects()).rejects.toMatchObject({ code: "workspace_required" });
  });
});
