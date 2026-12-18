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

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms);
  });
}

function ensureCsrfCookie(): void {
  if (typeof document === "undefined") {
    return;
  }
  if (!readCookie("csrf_token")) {
    writeCookie("csrf_token", "mock-csrf-token");
  }
}

export async function handleMockRequest<T>(request: MockRequest): Promise<T> {
  ensureCsrfCookie();
  await wait(30);
  const method = request.method.toUpperCase();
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
    return route.handle(context) as T;
  }
  throw new ApiError({ status: 404, code: "not_found", message: "Route not found" });
}

export function resetMockDb(): void {
  db = createMockDb();
}
