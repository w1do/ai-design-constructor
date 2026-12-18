import type { Workspace, WorkspaceRole } from "../types";
import { ApiError } from "../errors";
import type { MockDb } from "./db";

export type MockQuery = Record<string, string | number | boolean | string[] | undefined | null>;

export interface MockRequest {
  method: string;
  path: string;
  body?: unknown;
  query?: MockQuery;
  workspaceId: string | null;
}

export interface MockContext extends MockRequest {
  db: MockDb;
  params: string[];
}

export interface MockRoute {
  method: string;
  pattern: RegExp;
  handle: (ctx: MockContext) => unknown | Promise<unknown>;
}

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function requireBody<T>(ctx: MockContext): T {
  if (ctx.body === null || typeof ctx.body !== "object" || ctx.body instanceof FormData) {
    throw new ApiError({ status: 422, code: "validation_failed", message: "Body is required" });
  }
  return ctx.body as T;
}

export function requireForm(ctx: MockContext): FormData {
  if (!(ctx.body instanceof FormData)) {
    throw new ApiError({
      status: 422,
      code: "validation_failed",
      message: "Multipart body is required",
    });
  }
  return ctx.body;
}

export function requireWorkspace(ctx: MockContext): Workspace {
  if (!ctx.workspaceId) {
    throw new ApiError({
      status: 400,
      code: "workspace_required",
      message: "X-Workspace-Id header is required",
    });
  }
  if (!uuidPattern.test(ctx.workspaceId)) {
    throw new ApiError({
      status: 422,
      code: "validation_failed",
      message: "Invalid X-Workspace-Id header",
    });
  }
  const workspace = ctx.db.workspaces.find((item) => item.id === ctx.workspaceId);
  if (!workspace) {
    throw new ApiError({ status: 404, code: "not_found", message: "Workspace not found" });
  }
  const members = ctx.db.memberships[workspace.id] ?? [];
  if (!members.some((member) => member.user_id === ctx.db.currentUserId)) {
    throw new ApiError({ status: 404, code: "not_found", message: "Workspace not found" });
  }
  return workspace;
}

export function requireRole(workspace: Workspace, roles: WorkspaceRole[]): void {
  if (!workspace.role || !roles.includes(workspace.role)) {
    throw new ApiError({ status: 403, code: "forbidden", message: "Role is not allowed" });
  }
}

export function validationError(details: Record<string, string>): ApiError {
  return new ApiError({
    status: 422,
    code: "validation_failed",
    message: "Validation failed",
    details,
  });
}

export function notFound(message: string): ApiError {
  return new ApiError({ status: 404, code: "not_found", message });
}

export function queryString(ctx: MockContext, key: string): string | undefined {
  const value = ctx.query?.[key];
  if (Array.isArray(value)) {
    return value[0];
  }
  if (value === undefined || value === null) {
    return undefined;
  }
  return String(value);
}

export function queryList(ctx: MockContext, key: string): string[] {
  const value = ctx.query?.[key];
  if (Array.isArray(value)) {
    return value;
  }
  if (value === undefined || value === null) {
    return [];
  }
  return [String(value)];
}
