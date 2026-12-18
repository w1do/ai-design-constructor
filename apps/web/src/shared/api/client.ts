import { env } from "@/shared/config/env";
import { readCookie } from "@/shared/lib/cookies";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { ApiError } from "./errors";

export type HttpMethod = "GET" | "POST" | "PATCH" | "PUT" | "DELETE";

export type QueryValue = string | number | boolean | null | undefined | string[];

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  query?: Record<string, QueryValue>;
  signal?: AbortSignal;
  skipAuth?: boolean;
  skipRefresh?: boolean;
}

let accessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;

const csrfCookieName = "uiforge_csrf";
const csrfHeaderName = "X-CSRF-Token";

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

function notifyUnauthorized(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("uiforge:unauthorized"));
  }
}

function buildUrl(path: string, query?: Record<string, QueryValue>): string {
  const url = new URL(`${env.apiUrl}${path.startsWith("/") ? path : `/${path}`}`);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === null || value === undefined) {
        continue;
      }
      if (Array.isArray(value)) {
        for (const item of value) {
          url.searchParams.append(key, item);
        }
      } else {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url.toString();
}

function isFormData(value: unknown): value is FormData {
  return typeof FormData !== "undefined" && value instanceof FormData;
}

function buildHeaders(method: HttpMethod, options: RequestOptions, token: string | null): Headers {
  const headers = new Headers({ Accept: "application/json" });
  if (options.body !== undefined && !isFormData(options.body)) {
    headers.set("Content-Type", "application/json");
  }
  const workspaceId = useWorkspaceStore.getState().activeWorkspaceId;
  if (workspaceId) {
    headers.set("X-Workspace-Id", workspaceId);
  }
  if (token && !options.skipAuth) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (method !== "GET") {
    const csrf = readCookie(csrfCookieName);
    if (csrf) {
      headers.set(csrfHeaderName, csrf);
    }
  }
  return headers;
}

function parseEnvelope(data: unknown, status: number): ApiError {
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

function unwrapBody(data: unknown): unknown {
  if (data !== null && typeof data === "object" && !Array.isArray(data) && "data" in data) {
    return (data as { data: unknown }).data;
  }
  return data;
}

async function parseResponse(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

async function refreshAccessToken(): Promise<string | null> {
  if (env.apiMocking) {
    const { handleMockRequest } = await import("./mocks/server");
    try {
      const data = await handleMockRequest<{ access_token: string }>({
        method: "POST",
        path: "/auth/refresh",
        workspaceId: useWorkspaceStore.getState().activeWorkspaceId,
      });
      accessToken = data.access_token;
      return accessToken;
    } catch {
      accessToken = null;
      return null;
    }
  }
  if (refreshPromise) {
    return refreshPromise;
  }
  refreshPromise = (async () => {
    const headers = new Headers({ Accept: "application/json" });
    const csrf = readCookie(csrfCookieName);
    if (csrf) {
      headers.set(csrfHeaderName, csrf);
    }
    let response: Response;
    try {
      response = await fetch(buildUrl("/auth/refresh"), {
        method: "POST",
        credentials: "include",
        headers,
        cache: "no-store",
      });
    } catch {
      accessToken = null;
      return null;
    }
    const data = await parseResponse(response);
    if (!response.ok) {
      accessToken = null;
      return null;
    }
    const token = unwrapBody(data);
    if (token && typeof token === "object" && "access_token" in token) {
      const value = (token as { access_token: unknown }).access_token;
      accessToken = typeof value === "string" ? value : null;
    } else {
      accessToken = null;
    }
    return accessToken;
  })();
  try {
    return await refreshPromise;
  } finally {
    refreshPromise = null;
  }
}

async function sendRequest(
  path: string,
  options: RequestOptions,
  method: HttpMethod,
  token: string | null,
): Promise<Response> {
  return fetch(buildUrl(path, options.query), {
    method,
    credentials: "include",
    headers: buildHeaders(method, options, token),
    body:
      options.body === undefined
        ? undefined
        : isFormData(options.body)
          ? options.body
          : JSON.stringify(options.body),
    signal: options.signal,
    cache: "no-store",
  });
}

function isAuthEndpoint(path: string): boolean {
  return (
    path.startsWith("/auth/login") ||
    path.startsWith("/auth/register") ||
    path.startsWith("/auth/refresh") ||
    path.startsWith("/auth/logout") ||
    path.startsWith("/billing/plans")
  );
}

async function requestJson(path: string, options: RequestOptions = {}): Promise<unknown> {
  const method = options.method ?? "GET";
  const workspaceId = useWorkspaceStore.getState().activeWorkspaceId;
  if (env.apiMocking) {
    const { handleMockRequest } = await import("./mocks/server");
    try {
      return await handleMockRequest<unknown>({
        method,
        path,
        body: options.body,
        query: options.query,
        workspaceId,
      });
    } catch (error) {
      if (error instanceof ApiError && error.code === "unauthorized") {
        notifyUnauthorized();
      }
      throw error;
    }
  }
  const needsAuth = !options.skipAuth && !isAuthEndpoint(path);
  if (needsAuth && !accessToken) {
    await refreshAccessToken();
  }
  let response: Response;
  try {
    response = await sendRequest(path, options, method, accessToken);
  } catch {
    throw new ApiError({ status: 0, code: "network_error", message: "Network error" });
  }
  if (response.status === 401 && needsAuth && !options.skipRefresh) {
    const renewed = await refreshAccessToken();
    if (renewed) {
      try {
        response = await sendRequest(path, options, method, renewed);
      } catch {
        throw new ApiError({ status: 0, code: "network_error", message: "Network error" });
      }
    }
  }
  const data = await parseResponse(response);
  if (!response.ok) {
    const error = parseEnvelope(data, response.status);
    if (response.status === 401 && !isAuthEndpoint(path)) {
      accessToken = null;
      notifyUnauthorized();
    }
    throw error;
  }
  return unwrapBody(data);
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  return (await requestJson(path, options)) as T;
}

export async function apiRequestBlob(path: string, options: RequestOptions = {}): Promise<Blob> {
  const method = options.method ?? "GET";
  const workspaceId = useWorkspaceStore.getState().activeWorkspaceId;
  if (env.apiMocking) {
    const { handleMockRequest } = await import("./mocks/server");
    const result = await handleMockRequest<unknown>({
      method,
      path,
      query: options.query,
      workspaceId,
    });
    if (result instanceof Blob) {
      return result;
    }
    return new Blob([JSON.stringify(result)], { type: "application/zip" });
  }
  if (!accessToken) {
    await refreshAccessToken();
  }
  let response: Response;
  try {
    response = await sendRequest(path, options, method, accessToken);
  } catch {
    throw new ApiError({ status: 0, code: "network_error", message: "Network error" });
  }
  if (response.status === 401) {
    const renewed = await refreshAccessToken();
    if (renewed) {
      response = await sendRequest(path, options, method, renewed);
    }
  }
  if (!response.ok) {
    const data = await parseResponse(response);
    throw parseEnvelope(data, response.status);
  }
  return response.blob();
}
