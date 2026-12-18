import { ApiError } from "../../errors";
import type {
  Invitation,
  InviteRequest,
  LlmCheckResult,
  LlmSettings,
  LlmSettingsUpdate,
  Membership,
  Workspace,
  WorkspaceRole,
  WorkspaceUpdate,
} from "../../types";
import {
  requireBody,
  requireRole,
  requireWorkspaceAccess,
  validationError,
  type MockRoute,
} from "../context";
import { nextMockId } from "../db";

const roleValues: WorkspaceRole[] = ["admin", "editor", "viewer"];
const themeValues = ["dark", "light", "system"] as const;
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const logoDataPattern = /^data:image\/(png|jpeg|webp|svg\+xml);base64,[A-Za-z0-9+/=]+$/;

function isAllowedLogoUrl(value: string): boolean {
  if (value.length > 2_000_000) {
    return false;
  }
  if (logoDataPattern.test(value)) {
    return true;
  }
  try {
    const parsed = new URL(value);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

function isRole(value: unknown): value is WorkspaceRole {
  return typeof value === "string" && roleValues.includes(value as WorkspaceRole);
}

function updateWorkspace(ctx: Parameters<MockRoute["handle"]>[0], workspace: Workspace): Workspace {
  const body = requireBody<WorkspaceUpdate>(ctx);
  requireRole(workspace, ["admin"]);
  if (body.name !== undefined) {
    const name = typeof body.name === "string" ? body.name.trim() : "";
    if (name.length < 2 || name.length > 80) {
      throw validationError({ name: "Название от 2 до 80 символов" });
    }
    workspace.name = name;
  }
  return workspace;
}

function updateBranding(ctx: Parameters<MockRoute["handle"]>[0], workspace: Workspace): Workspace {
  const body = requireBody<{ logoUrl?: string | null; name?: string; theme?: string }>(ctx);
  requireRole(workspace, ["admin"]);
  if (workspace.plan !== "studio") {
    throw new ApiError({
      status: 403,
      code: "plan_required",
      message: "White Label is available on Studio",
    });
  }
  if (body.name !== undefined) {
    const name = typeof body.name === "string" ? body.name.trim() : "";
    if (name.length < 2 || name.length > 80) {
      throw validationError({ name: "Название от 2 до 80 символов" });
    }
    workspace.branding.name = name;
  }
  if (body.theme !== undefined) {
    if (!themeValues.includes(body.theme as (typeof themeValues)[number])) {
      throw validationError({ theme: "Неизвестная тема" });
    }
    workspace.branding.theme = body.theme as (typeof themeValues)[number];
  }
  if (body.logoUrl !== undefined) {
    if (body.logoUrl === null) {
      workspace.branding.logoUrl = null;
    } else if (typeof body.logoUrl === "string" && isAllowedLogoUrl(body.logoUrl)) {
      workspace.branding.logoUrl = body.logoUrl;
    } else {
      throw validationError({ logoUrl: "Недопустимый логотип" });
    }
  }
  return workspace;
}

function readRole(value: unknown): WorkspaceRole {
  if (!isRole(value)) {
    throw validationError({ role: "Неизвестная роль" });
  }
  return value;
}

function updateMemberRole(
  ctx: Parameters<MockRoute["handle"]>[0],
  workspace: Workspace,
): Membership {
  const members = ctx.db.memberships[workspace.id] ?? [];
  const member = members.find((item) => item.id === ctx.params[1]);
  if (!member) {
    throw new ApiError({ status: 404, code: "not_found", message: "Member not found" });
  }
  const body = requireBody<{ role: unknown }>(ctx);
  const role = readRole(body.role);
  const admins = members.filter((item) => item.role === "admin");
  if (member.role === "admin" && role !== "admin" && admins.length === 1) {
    throw validationError({ role: "В workspace должен остаться администратор" });
  }
  member.role = role;
  return member;
}

function createInvitation(
  ctx: Parameters<MockRoute["handle"]>[0],
  workspace: Workspace,
): Invitation {
  requireRole(workspace, ["admin"]);
  const body = requireBody<InviteRequest>(ctx);
  const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
  if (!emailPattern.test(email)) {
    throw validationError({ email: "Некорректная почта" });
  }
  const role = readRole(body.role);
  const members = ctx.db.memberships[workspace.id] ?? [];
  const invitations = ctx.db.invitations[workspace.id] ?? [];
  if (
    members.some((item) => item.email.toLowerCase() === email) ||
    invitations.some((item) => item.status === "pending" && item.email.toLowerCase() === email)
  ) {
    throw validationError({ email: "Этот пользователь уже в workspace или приглашён" });
  }
  const invitation: Invitation = {
    id: nextMockId(ctx.db, "inv"),
    email,
    role,
    status: "pending",
    createdAt: new Date().toISOString(),
  };
  ctx.db.invitations[workspace.id] = [...invitations, invitation];
  return invitation;
}

function updateLlm(ctx: Parameters<MockRoute["handle"]>[0], workspace: Workspace): LlmSettings {
  requireRole(workspace, ["admin"]);
  const body = requireBody<LlmSettingsUpdate & { apiKey?: string }>(ctx);
  const settings = ctx.db.llm[workspace.id];
  const baseUrl = typeof body.baseUrl === "string" ? body.baseUrl.trim() : "";
  try {
    const parsed = new URL(baseUrl);
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
      throw new Error("Unsupported protocol");
    }
  } catch {
    throw validationError({ baseUrl: "Укажите корректный URL" });
  }
  const model = typeof body.model === "string" ? body.model.trim() : "";
  if (!model || model.length > 100) {
    throw validationError({ model: "Укажите модель" });
  }
  settings.baseUrl = baseUrl;
  settings.model = model;
  if (typeof body.apiKey === "string" && body.apiKey.trim().length > 0) {
    const key = body.apiKey.trim();
    settings.apiKeyMasked = `••••••••${key.slice(-4)}`;
    settings.configured = true;
    settings.status = "unknown";
    settings.statusMessage = null;
    settings.lastCheckedAt = null;
  }
  return settings;
}

function checkLlm(ctx: Parameters<MockRoute["handle"]>[0], workspace: Workspace): LlmCheckResult {
  requireRole(workspace, ["admin", "editor"]);
  const settings = ctx.db.llm[workspace.id];
  if (!settings.configured) {
    throw new ApiError({
      status: 400,
      code: "llm_unavailable",
      message: "LLM is not configured",
    });
  }
  const failed =
    settings.model.toLowerCase().includes("error") || settings.baseUrl.includes("fail");
  const checkedAt = new Date().toISOString();
  settings.lastCheckedAt = checkedAt;
  settings.status = failed ? "error" : "ok";
  settings.statusMessage = failed ? "Модель не ответила" : "Модель отвечает";
  return {
    status: failed ? "error" : "ok",
    message: settings.statusMessage,
    checkedAt,
  };
}

export const workspaceRoutes: MockRoute[] = [
  {
    method: "GET",
    pattern: /^\/workspaces$/,
    handle: (ctx) => ctx.db.workspaces,
  },
  {
    method: "PATCH",
    pattern: /^\/workspaces\/([^/]+)$/,
    handle: (ctx) => updateWorkspace(ctx, requireWorkspaceAccess(ctx, ctx.params[0])),
  },
  {
    method: "PATCH",
    pattern: /^\/workspaces\/([^/]+)\/branding$/,
    handle: (ctx) => updateBranding(ctx, requireWorkspaceAccess(ctx, ctx.params[0])),
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/([^/]+)\/members$/,
    handle: (ctx) => {
      const workspace = requireWorkspaceAccess(ctx, ctx.params[0]);
      return ctx.db.memberships[workspace.id] ?? [];
    },
  },
  {
    method: "PATCH",
    pattern: /^\/workspaces\/([^/]+)\/members\/([^/]+)$/,
    handle: (ctx) => {
      const workspace = requireWorkspaceAccess(ctx, ctx.params[0]);
      requireRole(workspace, ["admin"]);
      return updateMemberRole(ctx, workspace);
    },
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/([^/]+)\/invitations$/,
    handle: (ctx) => {
      const workspace = requireWorkspaceAccess(ctx, ctx.params[0]);
      return (ctx.db.invitations[workspace.id] ?? []).filter((item) => item.status === "pending");
    },
  },
  {
    method: "POST",
    pattern: /^\/workspaces\/([^/]+)\/invitations$/,
    handle: (ctx) => createInvitation(ctx, requireWorkspaceAccess(ctx, ctx.params[0])),
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/([^/]+)\/settings\/llm$/,
    handle: (ctx) => {
      const workspace = requireWorkspaceAccess(ctx, ctx.params[0]);
      return ctx.db.llm[workspace.id];
    },
  },
  {
    method: "PUT",
    pattern: /^\/workspaces\/([^/]+)\/settings\/llm$/,
    handle: (ctx) => updateLlm(ctx, requireWorkspaceAccess(ctx, ctx.params[0])),
  },
  {
    method: "POST",
    pattern: /^\/workspaces\/([^/]+)\/settings\/llm\/check$/,
    handle: (ctx) => checkLlm(ctx, requireWorkspaceAccess(ctx, ctx.params[0])),
  },
];
