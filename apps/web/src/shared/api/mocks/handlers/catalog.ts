import { designSystemSpecSchema } from "@/shared/spec/schema";
import { ApiError } from "../../errors";
import type {
  LoginRequest,
  PresetCreateRequest,
  PresetDetail,
  PresetSummary,
  RegisterRequest,
} from "../../types";
import {
  notFound,
  queryList,
  queryString,
  requireBody,
  requireRole,
  requireWorkspace,
  validationError,
  type MockRoute,
} from "../context";
import { nextMockId } from "../db";
import type { MockUser } from "../seed";

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const tagPattern = /^[a-z][a-z0-9-]{0,30}$/;

function summary(preset: PresetDetail): PresetSummary {
  return {
    id: preset.id,
    source: preset.source,
    name: preset.name,
    description: preset.description,
    project_type: preset.project_type,
    tags: [...preset.tags],
    created_at: preset.created_at,
  };
}

function tokens(now: number) {
  return {
    access_token: "mock-access-token",
    token_type: "bearer" as const,
    expires_in: 900,
    expires_at: new Date(now + 900_000).toISOString(),
    csrf_token: "mock-csrf-token",
  };
}

function readEmail(value: unknown): string {
  if (typeof value !== "string" || !emailPattern.test(value.trim())) {
    throw validationError({ email: "Некорректная почта" });
  }
  return value.trim().toLowerCase();
}

function readPassword(value: unknown, minLength: number): string {
  if (typeof value !== "string" || value.length < minLength || value.length > 128) {
    throw validationError({ password: `Пароль должен быть от ${minLength} символов` });
  }
  return value;
}

export const catalogRoutes: MockRoute[] = [
  {
    method: "POST",
    pattern: /^\/auth\/register$/,
    handle: (ctx) => {
      const body = requireBody<RegisterRequest & { display_name?: string | null }>(ctx);
      const email = readEmail(body.email);
      readPassword(body.password, 10);
      const existing = ctx.db.users.find((user) => user.email === email);
      if (!existing) {
        const displayName =
          typeof body.display_name === "string" && body.display_name.trim().length > 0
            ? body.display_name.trim()
            : (email.split("@")[0] ?? email);
        const user: MockUser = {
          id: nextMockId(ctx.db, "user"),
          email,
          display_name: displayName,
          password: body.password,
        };
        ctx.db.users.push(user);
      }
      return { status: "registered" as const };
    },
  },
  {
    method: "POST",
    pattern: /^\/auth\/login$/,
    handle: (ctx) => {
      const body = requireBody<LoginRequest>(ctx);
      const email = readEmail(body.email);
      const password = readPassword(body.password, 1);
      const user = ctx.db.users.find((item) => item.email === email && item.password === password);
      if (!user) {
        throw new ApiError({
          status: 401,
          code: "invalid_credentials",
          message: "Неверная почта или пароль",
        });
      }
      ctx.db.currentUserId = user.id;
      ctx.db.sessionAuthenticated = true;
      return tokens(Date.now());
    },
  },
  {
    method: "POST",
    pattern: /^\/auth\/refresh$/,
    handle: (ctx) => {
      if (!ctx.db.sessionAuthenticated) {
        throw new ApiError({
          status: 401,
          code: "invalid_refresh_token",
          message: "Refresh-токен недействителен",
        });
      }
      return tokens(Date.now());
    },
  },
  {
    method: "POST",
    pattern: /^\/auth\/logout$/,
    handle: (ctx) => {
      ctx.db.sessionAuthenticated = false;
      return { status: "logged_out" as const };
    },
  },
  {
    method: "GET",
    pattern: /^\/auth\/me$/,
    handle: (ctx) => {
      const user = ctx.db.users.find((item) => item.id === ctx.db.currentUserId);
      if (!user) {
        throw new ApiError({ status: 401, code: "unauthorized", message: "Требуется авторизация" });
      }
      return { id: user.id, email: user.email, display_name: user.display_name };
    },
  },
  {
    method: "POST",
    pattern: /^\/llm\/check$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin", "editor"]);
      if (!ctx.db.llmConfigured) {
        throw new ApiError({
          status: 503,
          code: "llm_not_configured",
          message: "LLM не настроена",
        });
      }
      if (ctx.db.llmFailure) {
        throw new ApiError({
          status: 502,
          code: "llm_unavailable",
          message: "LLM недоступна",
        });
      }
      return {
        ok: true,
        model: "deepseek-v4.1-flash",
        base_url: "https://opencode.ai/inference/go/openai/v1",
        timeout_seconds: 120,
      };
    },
  },
  {
    method: "GET",
    pattern: /^\/presets$/,
    handle: (ctx) => {
      requireWorkspace(ctx);
      const search = (queryString(ctx, "search") ?? "").trim().toLowerCase();
      const tags = queryList(ctx, "tags").map((tag) => tag.trim().toLowerCase());
      const projectType = queryString(ctx, "project_type");
      const match = queryString(ctx, "match") === "all" ? "all" : "any";
      const filtered = ctx.db.presets.filter((preset) => {
        if (projectType && preset.project_type !== projectType) {
          return false;
        }
        const presetTags = preset.tags.map((tag) => tag.toLowerCase());
        if (tags.length > 0) {
          const matches =
            match === "all"
              ? tags.every((tag) => presetTags.includes(tag))
              : tags.some((tag) => presetTags.includes(tag));
          if (!matches) {
            return false;
          }
        }
        if (
          search &&
          !preset.name.toLowerCase().includes(search) &&
          !presetTags.some((tag) => tag.includes(search))
        ) {
          return false;
        }
        return true;
      });
      filtered.sort((left, right) => {
        const byName = left.name.toLowerCase().localeCompare(right.name.toLowerCase());
        return byName !== 0 ? byName : left.id.localeCompare(right.id);
      });
      return { data: filtered.map(summary), next_cursor: null };
    },
  },
  {
    method: "GET",
    pattern: /^\/presets\/([^/]+)$/,
    handle: (ctx) => {
      requireWorkspace(ctx);
      const presetId = ctx.params[0] ?? "";
      const preset = ctx.db.presets.find((item) => item.id === presetId);
      if (!preset) {
        throw notFound("Пресет не найден");
      }
      return preset;
    },
  },
  {
    method: "POST",
    pattern: /^\/presets$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin", "editor"]);
      const body = requireBody<PresetCreateRequest>(ctx);
      const name = typeof body.name === "string" ? body.name.trim() : "";
      if (!name || name.length > 120) {
        throw validationError({ name: "Название пресета от 1 до 120 символов" });
      }
      const tags = (body.tags ?? []).map((tag) => tag.trim().toLowerCase());
      if (tags.length > 20 || tags.some((tag) => !tagPattern.test(tag))) {
        throw validationError({ tags: "Некорректные теги" });
      }
      const content = structuredClone(body.content ?? {});
      const parsed = designSystemSpecSchema.safeParse(content);
      if (!parsed.success) {
        throw validationError({ content: "Спека пресета не прошла валидацию" });
      }
      const spec = structuredClone(parsed.data);
      spec.meta.name = name;
      const subscription = ctx.db.subscriptions[workspace.id];
      if (subscription && subscription.usage.presets >= subscription.limits.presets) {
        throw new ApiError({
          status: 402,
          code: "limit_exceeded",
          message: "Лимит пресетов исчерпан",
          details: {
            resource: "presets",
            limit: subscription.limits.presets,
            used: subscription.usage.presets,
          },
        });
      }
      const preset: PresetDetail = {
        id: nextMockId(ctx.db, "preset"),
        source: "workspace",
        name,
        description: body.description ?? spec.meta.description ?? null,
        project_type: spec.meta.project_type,
        tags,
        created_at: new Date().toISOString(),
        content: spec as unknown as Record<string, unknown>,
      };
      ctx.db.presets.push(preset);
      if (subscription) {
        subscription.usage.presets += 1;
      }
      return preset;
    },
  },
];
