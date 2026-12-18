import { writeCookie, readCookie } from "@/shared/lib/cookies";
import { ApiError } from "../errors";
import type { MockContext, MockRequest, MockRoute } from "./context";
import { createMockDb, type MockDb } from "./db";
import { billingRoutes } from "./handlers/billing";
import { catalogRoutes } from "./handlers/catalog";
import { projectRoutes } from "./handlers/projects";
import { workspaceRoutes } from "./handlers/workspaces";

let db: MockDb = createMockDb();

const routes: MockRoute[] = [
  ...catalogRoutes,
  ...workspaceRoutes,
  ...billingRoutes,
  ...projectRoutes,
];

const publicRoutes = [
  /^\/auth\/register$/,
  /^\/auth\/login$/,
  /^\/auth\/refresh$/,
  /^\/auth\/logout$/,
  /^\/billing\/plans$/,
];

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms);
  });
}

function ensureCsrfCookie(): void {
  if (typeof document === "undefined") {
    return;
  }
  if (!readCookie("uiforge_csrf")) {
    writeCookie("uiforge_csrf", "mock-csrf-token");
  }
}

function isPublic(method: string, path: string): boolean {
  if (method !== "GET" && path === "/auth/logout") {
    return true;
  }
  return publicRoutes.some((pattern) => pattern.test(path));
}

export async function handleMockRequest<T>(request: MockRequest): Promise<T> {
  ensureCsrfCookie();
  await wait(20);
  const method = request.method.toUpperCase();
  if (!isPublic(method, request.path) && !db.sessionAuthenticated) {
    throw new ApiError({ status: 401, code: "unauthorized", message: "Требуется авторизация" });
  }
  for (const route of routes) {
    if (route.method !== method) {
      continue;
    }
    const match = route.pattern.exec(request.path);
    if (!match) {
      continue;
    }
    const context: MockContext = {
      ...request,
      method,
      db,
      params: match.slice(1).map((part) => decodeURIComponent(part)),
    };
    return (await route.handle(context)) as T;
  }
  throw new ApiError({ status: 404, code: "not_found", message: "Route not found" });
}

export function resetMockDb(): void {
  db = createMockDb();
}

export function getMockDb(): MockDb {
  return db;
}

export function setMockSession(authenticated: boolean): void {
  db.sessionAuthenticated = authenticated;
}

export function setMockCheckoutFailure(failure: boolean): void {
  db.checkoutFailure = failure;
}

export function setMockLlm(configured: boolean, failure: boolean): void {
  db.llmConfigured = configured;
  db.llmFailure = failure;
}
