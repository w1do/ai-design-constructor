import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data }), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

async function loadClient(mocking: "true" | "false") {
  vi.resetModules();
  vi.stubEnv("NEXT_PUBLIC_API_MOCKING", mocking);
  const client = await import("./client");
  const { api } = await import("./endpoints");
  const { useWorkspaceStore } = await import("@/shared/store/workspaceStore");
  return { client, api, useWorkspaceStore };
}

describe("реальный API-клиент", () => {
  beforeEach(() => {
    document.cookie = "uiforge_csrf=; path=/; max-age=0";
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("хранит access-токен, шлёт Bearer, workspace и CSRF", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/login")) {
        return jsonResponse({
          access_token: "token-1",
          token_type: "bearer",
          expires_in: 900,
          expires_at: new Date().toISOString(),
          csrf_token: "csrf-1",
        });
      }
      if (url.endsWith("/auth/me")) {
        return jsonResponse({ id: "u1", email: "user@example.com", display_name: "Аня" });
      }
      return jsonResponse({ ok: true });
    });
    vi.stubGlobal("fetch", fetchMock);
    const { client, api, useWorkspaceStore } = await loadClient("false");
    useWorkspaceStore.setState({ activeWorkspaceId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" });
    await api.login({ email: "user@example.com", password: "correct-horse" });
    expect(client.getAccessToken()).toBe("token-1");
    const me = await client.apiRequest<{ display_name: string }>("/auth/me");
    expect(me.display_name).toBe("Аня");
    const meCall = fetchMock.mock.calls[1];
    expect(meCall).toBeDefined();
    const init = meCall?.[1] as RequestInit;
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer token-1");
    expect(headers.get("X-Workspace-Id")).toBe("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
    expect(init.credentials).toBe("include");
  });

  it("отправляет JSON и CSRF-заголовок для изменяющих запросов", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      jsonResponse({ id: "p1" }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const { client } = await loadClient("false");
    client.setAccessToken("token-1");
    document.cookie = "uiforge_csrf=csrf-123; path=/";
    await client.apiRequest("/projects", { method: "POST", body: { name: "Проект" } });
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Headers;
    expect(headers.get("X-CSRF-Token")).toBe("csrf-123");
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(init.body).toBe(JSON.stringify({ name: "Проект" }));
  });

  it("не задаёт Content-Type для multipart", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      jsonResponse({ data: [], next_cursor: null }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const { client } = await loadClient("false");
    client.setAccessToken("token-1");
    const form = new FormData();
    form.append("prompt", "Собери UI");
    await client.apiRequest("/projects/p1/generations", { method: "POST", body: form });
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Headers;
    expect(headers.get("Content-Type")).toBeNull();
    expect(init.body).toBe(form);
  });

  it("обновляет токен через refresh и повторяет запрос после 401", async () => {
    let projectsCalls = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/projects")) {
        projectsCalls += 1;
        if (projectsCalls === 1) {
          return new Response(
            JSON.stringify({ error: { code: "unauthorized", message: "Нет доступа" } }),
            { status: 401, headers: { "Content-Type": "application/json" } },
          );
        }
        return jsonResponse({ data: [{ id: "p1" }], next_cursor: null });
      }
      if (url.endsWith("/auth/refresh")) {
        const headers = init?.headers as Headers;
        expect(headers.get("X-CSRF-Token")).toBe("csrf-refresh");
        return jsonResponse({
          access_token: "token-2",
          token_type: "bearer",
          expires_in: 900,
          expires_at: new Date().toISOString(),
          csrf_token: "csrf-new",
        });
      }
      return jsonResponse({});
    });
    vi.stubGlobal("fetch", fetchMock);
    const { client } = await loadClient("false");
    document.cookie = "uiforge_csrf=csrf-refresh; path=/";
    client.setAccessToken("token-1");
    const result = await client.apiRequest<{ data: { id: string }[] }>("/projects");
    expect(result.data).toHaveLength(1);
    expect(client.getAccessToken()).toBe("token-2");
    expect(projectsCalls).toBe(2);
  });

  it("разбирает конверт ошибки 402", async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(
          JSON.stringify({
            error: {
              code: "limit_exceeded",
              message: "Лимит исчерпан",
              details: { resource: "projects", limit: 1, used: 1 },
              trace_id: "trace-1",
            },
          }),
          { status: 402, headers: { "Content-Type": "application/json" } },
        ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const { client } = await loadClient("false");
    client.setAccessToken("token-1");
    await expect(
      client.apiRequest("/projects", { method: "POST", body: { name: "x" } }),
    ).rejects.toMatchObject({
      code: "limit_exceeded",
      status: 402,
      traceId: "trace-1",
    });
  });
});

describe("мок-адаптер", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("возвращает пользователя и защищает маршруты после выхода", async () => {
    const { client } = await loadClient("true");
    const { resetMockDb, setMockSession } = await import("./mocks/server");
    resetMockDb();
    setMockSession(true);
    const me = await client.apiRequest<{ display_name: string }>("/auth/me");
    expect(me.display_name).toBe("Денис");
    await client.apiRequest("/auth/logout", { method: "POST" });
    await expect(client.apiRequest("/auth/me")).rejects.toMatchObject({ code: "unauthorized" });
  });
});
