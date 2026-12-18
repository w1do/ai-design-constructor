import { ApiError } from "../../errors";
import type { LoginRequest, RegisterRequest } from "../../types";
import { requireBody, validationError, type MockRoute } from "../context";

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function readEmail(value: unknown): string {
  if (typeof value !== "string" || !emailPattern.test(value.trim())) {
    throw validationError({ email: "Некорректная почта" });
  }
  return value.trim().toLowerCase();
}

function readPassword(value: unknown): string {
  if (typeof value !== "string" || value.length < 6) {
    throw validationError({ password: "Пароль короче 6 символов" });
  }
  return value;
}

export const catalogRoutes: MockRoute[] = [
  {
    method: "GET",
    pattern: /^\/me$/,
    handle: (ctx) => ctx.db.users[0],
  },
  {
    method: "GET",
    pattern: /^\/presets$/,
    handle: (ctx) => ctx.db.presets,
  },
  {
    method: "POST",
    pattern: /^\/auth\/login$/,
    handle: (ctx) => {
      const body = requireBody<LoginRequest>(ctx);
      readEmail(body.email);
      readPassword(body.password);
      ctx.db.sessionAuthenticated = true;
      return { user: ctx.db.users[0] };
    },
  },
  {
    method: "POST",
    pattern: /^\/auth\/register$/,
    handle: (ctx) => {
      const body = requireBody<RegisterRequest>(ctx);
      const email = readEmail(body.email);
      readPassword(body.password);
      const name = typeof body.name === "string" ? body.name.trim() : "";
      if (name.length < 2) {
        throw validationError({ name: "Укажите имя" });
      }
      const user = { id: ctx.db.users[0].id, name, email };
      ctx.db.users[0] = user;
      ctx.db.sessionAuthenticated = true;
      return { user };
    },
  },
  {
    method: "POST",
    pattern: /^\/auth\/logout$/,
    handle: (ctx) => {
      ctx.db.sessionAuthenticated = false;
      return { ok: true };
    },
  },
  {
    method: "GET",
    pattern: /^\/plans$/,
    handle: (ctx) => ctx.db.plans,
  },
  {
    method: "GET",
    pattern: /^\/exports$/,
    handle: (ctx) => {
      if (!ctx.workspaceId) {
        throw new ApiError({
          status: 400,
          code: "workspace_required",
          message: "X-Workspace-Id header is required",
        });
      }
      const projectIds = new Set(
        ctx.db.projects
          .filter((project) => project.workspaceId === ctx.workspaceId)
          .map((project) => project.id),
      );
      return ctx.db.exports.filter((job) => projectIds.has(job.projectId));
    },
  },
];
