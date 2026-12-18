import { ApiError } from "../../errors";
import type {
  Branding,
  BrandingUpdate,
  Invitation,
  InvitationCreateRequest,
  Member,
  Workspace,
  WorkspaceCreateRequest,
  WorkspaceRole,
  WorkspaceUpdateRequest,
} from "../../types";
import {
  notFound,
  requireBody,
  requireForm,
  requireRole,
  requireWorkspace,
  validationError,
  type MockContext,
  type MockRoute,
} from "../context";
import { nextMockId } from "../db";

const roleValues: WorkspaceRole[] = ["admin", "editor", "viewer"];
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const slugPattern = /^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/;
const themeKeyPattern = /^[a-z][a-z0-9_-]{0,39}$/;
const hexPattern = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;
const logoTypes = ["image/png", "image/webp", "image/svg+xml"];
const maxLogoBytes = 1024 * 1024;

function isRole(value: unknown): value is WorkspaceRole {
  return typeof value === "string" && roleValues.includes(value as WorkspaceRole);
}

function membersOf(ctx: MockContext, workspaceId: string): Member[] {
  return ctx.db.memberships[workspaceId] ?? [];
}

function brandingView(ctx: MockContext, workspaceId: string): Branding {
  const branding = ctx.db.brandings[workspaceId];
  const subscription = ctx.db.subscriptions[workspaceId];
  const plan = ctx.db.plans.find((item) => item.code === subscription?.plan);
  return {
    ...branding,
    white_label_available: Boolean(plan?.white_label),
  };
}

function readRole(value: unknown): WorkspaceRole {
  if (!isRole(value)) {
    throw validationError({ role: "Неизвестная роль" });
  }
  return value;
}

export const workspaceRoutes: MockRoute[] = [
  {
    method: "GET",
    pattern: /^\/workspaces$/,
    handle: (ctx) => {
      const items = ctx.db.workspaces.filter((workspace) =>
        membersOf(ctx, workspace.id).some((member) => member.user_id === ctx.db.currentUserId),
      );
      return { data: items, next_cursor: null };
    },
  },
  {
    method: "POST",
    pattern: /^\/workspaces$/,
    handle: (ctx) => {
      const body = requireBody<WorkspaceCreateRequest>(ctx);
      const name = typeof body.name === "string" ? body.name.trim() : "";
      if (!name || name.length > 120) {
        throw validationError({ name: "Название от 1 до 120 символов" });
      }
      const workspaceId = nextMockId(ctx.db, "workspace");
      const slug =
        typeof body.slug === "string" && body.slug.trim().length > 0
          ? body.slug.trim().toLowerCase()
          : `workspace-${workspaceId.slice(0, 8)}`;
      if (!slugPattern.test(slug)) {
        throw validationError({ slug: "Некорректный слаг" });
      }
      if (ctx.db.workspaces.some((item) => item.slug === slug)) {
        throw new ApiError({ status: 409, code: "conflict", message: "Слаг занят" });
      }
      const now = new Date().toISOString();
      const workspace: Workspace = {
        id: workspaceId,
        name,
        slug,
        role: "admin",
        created_at: now,
        updated_at: now,
      };
      ctx.db.workspaces.push(workspace);
      ctx.db.memberships[workspaceId] = [
        {
          user_id: ctx.db.currentUserId,
          email: ctx.db.users.find((user) => user.id === ctx.db.currentUserId)?.email ?? "",
          display_name:
            ctx.db.users.find((user) => user.id === ctx.db.currentUserId)?.display_name ?? name,
          role: "admin",
          joined_at: now,
        },
      ];
      const freePlan = ctx.db.plans.find((plan) => plan.code === "free");
      const limits = freePlan?.limits ?? {
        projects: 1,
        generations_per_month: 10,
        presets: 3,
        members: 1,
      };
      ctx.db.subscriptions[workspaceId] = {
        workspace_id: workspaceId,
        plan: "free",
        plan_name: "Free",
        status: "active",
        current_period_end: null,
        white_label_available: false,
        limits,
        usage: {
          period_start: new Date().toISOString().slice(0, 10),
          projects: 0,
          generations: 0,
          presets: 0,
          members: 1,
        },
      };
      ctx.db.brandings[workspaceId] = {
        workspace_id: workspaceId,
        display_name: name,
        theme: {},
        logo_url: null,
        logo_content_type: null,
        logo_size_bytes: null,
        logo_updated_at: null,
        updated_at: now,
        white_label_available: false,
      };
      ctx.db.invitations[workspaceId] = [];
      return workspace;
    },
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/current$/,
    handle: (ctx) => requireWorkspace(ctx),
  },
  {
    method: "PATCH",
    pattern: /^\/workspaces\/current$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      const body = requireBody<WorkspaceUpdateRequest>(ctx);
      const name = typeof body.name === "string" ? body.name.trim() : "";
      if (!name || name.length > 120) {
        throw validationError({ name: "Название от 1 до 120 символов" });
      }
      workspace.name = name;
      workspace.updated_at = new Date().toISOString();
      return workspace;
    },
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/current\/members$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      return { data: membersOf(ctx, workspace.id), next_cursor: null };
    },
  },
  {
    method: "PATCH",
    pattern: /^\/workspaces\/current\/members\/([^/]+)$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      const members = membersOf(ctx, workspace.id);
      const member = members.find((item) => item.user_id === ctx.params[0]);
      if (!member) {
        throw notFound("Участник не найден");
      }
      const body = requireBody<{ role: unknown }>(ctx);
      const role = readRole(body.role);
      if (
        member.role === "admin" &&
        role !== "admin" &&
        members.filter((item) => item.role === "admin").length === 1
      ) {
        throw new ApiError({
          status: 409,
          code: "last_admin",
          message: "В workspace должен остаться администратор",
        });
      }
      member.role = role;
      return member;
    },
  },
  {
    method: "DELETE",
    pattern: /^\/workspaces\/current\/members\/([^/]+)$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      const members = membersOf(ctx, workspace.id);
      const index = members.findIndex((item) => item.user_id === ctx.params[0]);
      if (index < 0) {
        throw notFound("Участник не найден");
      }
      const target = members[index];
      if (
        target &&
        target.role === "admin" &&
        members.filter((item) => item.role === "admin").length === 1
      ) {
        throw new ApiError({
          status: 409,
          code: "last_admin",
          message: "Нельзя удалить последнего администратора",
        });
      }
      members.splice(index, 1);
      const subscription = ctx.db.subscriptions[workspace.id];
      if (subscription) {
        subscription.usage.members = members.length;
      }
      return null;
    },
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/current\/invitations$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      return { data: ctx.db.invitations[workspace.id] ?? [], next_cursor: null };
    },
  },
  {
    method: "POST",
    pattern: /^\/workspaces\/current\/invitations$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      const body = requireBody<InvitationCreateRequest>(ctx);
      const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
      if (!emailPattern.test(email)) {
        throw validationError({ email: "Некорректная почта" });
      }
      const role = readRole(body.role);
      if (membersOf(ctx, workspace.id).some((member) => member.email.toLowerCase() === email)) {
        throw new ApiError({
          status: 409,
          code: "already_member",
          message: "Пользователь уже состоит в workspace",
        });
      }
      const existing = ctx.db.invitations[workspace.id] ?? [];
      const rest = existing.filter((item) => item.email.toLowerCase() !== email);
      const now = new Date();
      const id = nextMockId(ctx.db, "invitation");
      const token = `mock-invite-token-${id}`;
      const invitation = {
        id,
        email,
        role,
        expires_at: new Date(now.getTime() + 7 * 86_400_000).toISOString(),
        expired: false,
        created_at: now.toISOString(),
        token,
      };
      ctx.db.invitations[workspace.id] = [...rest, invitation];
      return {
        id: invitation.id,
        email: invitation.email,
        role: invitation.role,
        expires_at: invitation.expires_at,
        expired: invitation.expired,
        created_at: invitation.created_at,
        token,
        accept_url: `http://localhost:3000/invitations/accept?token=${encodeURIComponent(token)}`,
      };
    },
  },
  {
    method: "POST",
    pattern: /^\/invitations\/accept$/,
    handle: (ctx) => {
      const body = requireBody<{ token: string }>(ctx);
      const token = typeof body.token === "string" ? body.token : "";
      let found: { workspaceId: string; invitation: Invitation & { token?: string } } | null = null;
      for (const [workspaceId, invitations] of Object.entries(ctx.db.invitations)) {
        const invitation = invitations.find(
          (item): item is Invitation & { token?: string } =>
            (item as Invitation & { token?: string }).token === token,
        );
        if (invitation) {
          found = { workspaceId, invitation };
          break;
        }
      }
      if (!found) {
        throw new ApiError({
          status: 400,
          code: "invitation_invalid",
          message: "Приглашение недействительно",
        });
      }
      if (new Date(found.invitation.expires_at).getTime() <= Date.now()) {
        throw new ApiError({
          status: 410,
          code: "invitation_expired",
          message: "Срок приглашения истёк",
        });
      }
      const user = ctx.db.users.find((item) => item.id === ctx.db.currentUserId);
      if (!user || user.email.toLowerCase() !== found.invitation.email.toLowerCase()) {
        throw new ApiError({ status: 403, code: "forbidden", message: "Доступ запрещён" });
      }
      const members = ctx.db.memberships[found.workspaceId] ?? [];
      if (!members.some((member) => member.user_id === user.id)) {
        members.push({
          user_id: user.id,
          email: user.email,
          display_name: user.display_name,
          role: found.invitation.role,
          joined_at: new Date().toISOString(),
        });
        ctx.db.memberships[found.workspaceId] = members;
      }
      ctx.db.invitations[found.workspaceId] = (ctx.db.invitations[found.workspaceId] ?? []).filter(
        (item) => item.id !== found.invitation.id,
      );
      const workspace = ctx.db.workspaces.find((item) => item.id === found.workspaceId);
      if (!workspace) {
        throw notFound("Workspace не найден");
      }
      return { workspace, role: found.invitation.role };
    },
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/current\/branding$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      return brandingView(ctx, workspace.id);
    },
  },
  {
    method: "PATCH",
    pattern: /^\/workspaces\/current\/branding$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      const body = requireBody<BrandingUpdate>(ctx);
      const branding = ctx.db.brandings[workspace.id];
      if (!branding) {
        throw notFound("Брендирование не найдено");
      }
      if ("display_name" in body) {
        if (body.display_name === null) {
          branding.display_name = null;
        } else if (typeof body.display_name === "string") {
          const trimmed = body.display_name.trim();
          if (!trimmed || trimmed.length > 120) {
            throw validationError({ display_name: "Название от 1 до 120 символов" });
          }
          branding.display_name = trimmed;
        } else {
          throw validationError({ display_name: "Некорректное название" });
        }
      }
      if ("theme" in body) {
        if (body.theme === null) {
          branding.theme = {};
        } else if (body.theme && typeof body.theme === "object") {
          const entries = Object.entries(body.theme);
          if (entries.length > 64) {
            throw validationError({ theme: "Не больше 64 токенов" });
          }
          for (const [key, value] of entries) {
            if (
              !themeKeyPattern.test(key) ||
              typeof value !== "string" ||
              !hexPattern.test(value)
            ) {
              throw validationError({ theme: "Некорректный токен темы" });
            }
          }
          branding.theme = { ...body.theme };
        } else {
          throw validationError({ theme: "Некорректная тема" });
        }
      }
      branding.updated_at = new Date().toISOString();
      return brandingView(ctx, workspace.id);
    },
  },
  {
    method: "PUT",
    pattern: /^\/workspaces\/current\/branding\/logo$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin"]);
      const form = requireForm(ctx);
      const file = form.get("logo");
      if (!(file instanceof File)) {
        throw validationError({ logo: "Файл логотипа обязателен" });
      }
      if (!logoTypes.includes(file.type)) {
        throw validationError({ logo: "Допустимы PNG, WebP или SVG" });
      }
      if (file.size > maxLogoBytes) {
        throw new ApiError({
          status: 413,
          code: "payload_too_large",
          message: "Логотип больше 1 МБ",
        });
      }
      ctx.db.logos[workspace.id] = file;
      const branding = ctx.db.brandings[workspace.id];
      if (!branding) {
        throw notFound("Брендирование не найдено");
      }
      const now = new Date().toISOString();
      branding.logo_url = "/api/v1/workspaces/current/branding/logo";
      branding.logo_content_type = file.type;
      branding.logo_size_bytes = file.size;
      branding.logo_updated_at = now;
      branding.updated_at = now;
      return brandingView(ctx, workspace.id);
    },
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/current\/branding\/logo$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      const logo = ctx.db.logos[workspace.id];
      if (!logo) {
        throw notFound("Логотип не загружен");
      }
      return logo;
    },
  },
  {
    method: "GET",
    pattern: /^\/workspaces\/current\/white-label$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      const view = brandingView(ctx, workspace.id);
      if (!view.white_label_available) {
        throw new ApiError({
          status: 402,
          code: "plan_required",
          message: "White Label доступен на тарифе Studio",
          details: { required_plan: "studio" },
        });
      }
      return view;
    },
  },
];
