import type { Workspace, WorkspaceRole } from "../types";
import { ApiError } from "../errors";
import type { MockDb } from "./db";

export type MockQuery = Record<string, string | number | boolean | undefined>;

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
  handle: (ctx: MockContext) => unknown;
}

export function requireBody<T>(ctx: MockContext): T {
  if (ctx.body === null || typeof ctx.body !== "object") {
    throw new ApiError({ status: 422, code: "validation_failed", message: "Body is required" });
  }
  return ctx.body as T;
}

export function requireWorkspace(ctx: MockContext): Workspace {
  if (!ctx.workspaceId) {
    throw new ApiError({
      status: 400,
      code: "workspace_required",
      message: "X-Workspace-Id header is required",
    });
  }
  return requireWorkspaceAccess(ctx, ctx.workspaceId);
}

export function requireWorkspaceAccess(ctx: MockContext, workspaceId: string): Workspace {
  const workspace = ctx.db.workspaces.find((item) => item.id === workspaceId);
  if (!workspace) {
    throw new ApiError({ status: 404, code: "not_found", message: "Workspace not found" });
  }
  if (ctx.workspaceId && ctx.workspaceId !== workspaceId) {
    throw new ApiError({ status: 403, code: "forbidden", message: "Workspace access denied" });
  }
  const members = ctx.db.memberships[workspaceId] ?? [];
  if (members.length === 0) {
    throw new ApiError({ status: 403, code: "forbidden", message: "Workspace access denied" });
  }
  return workspace;
}

export function requireRole(workspace: Workspace, roles: WorkspaceRole[]): void {
  if (!roles.includes(workspace.role)) {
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
