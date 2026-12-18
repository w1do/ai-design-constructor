import { env } from "@/shared/config/env";
import { readCookie } from "@/shared/lib/cookies";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { ApiError } from "./errors";

export type HttpMethod = "GET" | "POST" | "PATCH" | "PUT" | "DELETE";

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined>;
  signal?: AbortSignal;
}

function buildUrl(path: string, query?: RequestOptions["query"]): string {
  const url = new URL(`${env.apiUrl}${path.startsWith("/") ? path : `/${path}`}`);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined) {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url.toString();
}

function buildHeaders(method: HttpMethod, workspaceId: string | null, hasBody: boolean): Headers {
  const headers = new Headers({ Accept: "application/json" });
  if (hasBody) {
    headers.set("Content-Type", "application/json");
  }
  if (workspaceId) {
    headers.set("X-Workspace-Id", workspaceId);
  }
  if (method !== "GET") {
    const csrf = readCookie("csrf_token");
    if (csrf) {
      headers.set("X-CSRF-Token", csrf);
    }
  }
  return headers;
}

function readEnvelope(data: unknown, status: number): ApiError {
  if (data !== null && typeof data === "object" && "error" in data) {
    const error = (data as { error: unknown }).error;
    if (error !== null && typeof error === "object") {
      const record = error as Record<string, unknown>;
      return new ApiError({
        status,
        code: typeof record.code === "string" ? record.code : "unknown_error",
        message: typeof record.message === "string" ? record.message : "Request failed",
        details: record.details,
        traceId: typeof record.trace_id === "string" ? record.trace_id : undefined,
      });
    }
  }
  return new ApiError({ status, code: "unknown_error", message: "Request failed" });
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const method = options.method ?? "GET";
  const workspaceId = useWorkspaceStore.getState().activeWorkspaceId;
  if (env.apiMocking) {
    const { handleMockRequest } = await import("./mocks/server");
    return handleMockRequest<T>({
      method,
      path,
      body: options.body,
      query: options.query,
      workspaceId,
    });
  }
  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method,
      credentials: "include",
      headers: buildHeaders(method, workspaceId, options.body !== undefined),
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
      cache: "no-store",
    });
  } catch {
    throw new ApiError({ status: 0, code: "network_error", message: "Network error" });
  }
  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      data = null;
    }
  }
  if (!response.ok) {
    throw readEnvelope(data, response.status);
  }
  return data as T;
}
