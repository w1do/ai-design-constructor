import { applyJsonPatch, type JsonPatch } from "@/shared/spec/patch";
import { designSystemSpecSchema } from "@/shared/spec/schema";
import { ApiError } from "../../errors";
import type {
  ExportJob,
  GenerationRun,
  Project,
  ProjectCreateRequest,
  ProjectUpdateRequest,
  Reference,
  SpecRecord,
} from "../../types";
import {
  notFound,
  queryString,
  requireBody,
  requireForm,
  requireRole,
  requireWorkspace,
  validationError,
  type MockContext,
  type MockRoute,
} from "../context";
import { nextMockId } from "../db";
import { toGenerationRun } from "../runs";
import type { MockExport } from "../seed";

const allowedReferenceTypes = ["image/png", "image/jpeg", "image/webp"];
const maxReferences = 50;
const maxReferenceBytes = 10 * 1024 * 1024;
const stageDurationMs = 1800;
const sha256Placeholder = "0".repeat(64);

interface ResourceLimits {
  projects: number;
  generations: number;
  presets: number;
  members: number;
}

function resourceLimits(
  ctx: MockContext,
  workspaceId: string,
): {
  limits: ResourceLimits | null;
  used: ResourceLimits | null;
  planCode: string | null;
} {
  const subscription = ctx.db.subscriptions[workspaceId];
  if (!subscription) {
    return { limits: null, used: null, planCode: null };
  }
  return {
    limits: {
      projects: subscription.limits.projects,
      generations: subscription.limits.generations_per_month,
      presets: subscription.limits.presets,
      members: subscription.limits.members,
    },
    used: {
      projects: subscription.usage.projects,
      generations: subscription.usage.generations,
      presets: subscription.usage.presets,
      members: subscription.usage.members,
    },
    planCode: subscription.plan,
  };
}

function suggestPlan(
  ctx: MockContext,
  workspaceId: string,
  resource: keyof ResourceLimits,
  used: number,
): string | null {
  const current = ctx.db.subscriptions[workspaceId];
  const currentPlan = ctx.db.plans.find((plan) => plan.code === current?.plan);
  const currentPrice = currentPlan?.price_minor ?? 0;
  const candidates = ctx.db.plans
    .filter((plan) => plan.price_minor > currentPrice)
    .sort((left, right) => left.price_minor - right.price_minor);
  for (const plan of candidates) {
    const limit =
      resource === "generations"
        ? plan.limits.generations_per_month
        : resource === "projects"
          ? plan.limits.projects
          : resource === "presets"
            ? plan.limits.presets
            : plan.limits.members;
    if (limit > used) {
      return plan.code;
    }
  }
  return null;
}

function checkLimit(ctx: MockContext, workspaceId: string, resource: keyof ResourceLimits): void {
  const { limits, used } = resourceLimits(ctx, workspaceId);
  if (!limits || !used) {
    return;
  }
  const limit = limits[resource];
  const usedCount = used[resource];
  if (usedCount >= limit) {
    throw new ApiError({
      status: 402,
      code: "limit_exceeded",
      message: "Лимит тарифа исчерпан",
      details: {
        resource: resource === "generations" ? "generations" : resource,
        limit,
        used: usedCount,
        suggested_plan: suggestPlan(ctx, workspaceId, resource, usedCount),
      },
    });
  }
}

function findProject(ctx: MockContext, projectId: string): Project {
  const workspace = requireWorkspace(ctx);
  const project = ctx.db.projects.find(
    (item) => item.id === projectId && item.workspace_id === workspace.id,
  );
  if (!project) {
    throw notFound("Проект не найден");
  }
  return project;
}

function referenceList(ctx: MockContext, projectId: string): Reference[] {
  return ctx.db.references[projectId] ?? [];
}

function saveReferences(ctx: MockContext, project: Project, files: File[]): Reference[] {
  const existing = referenceList(ctx, project.id);
  if (existing.length + files.length > maxReferences) {
    throw validationError({ files: "Не больше 50 референсов" });
  }
  const created: Reference[] = [];
  const now = new Date().toISOString();
  for (const file of files) {
    if (!allowedReferenceTypes.includes(file.type)) {
      throw validationError({ files: "Допустимы PNG, JPEG или WebP" });
    }
    if (file.size > maxReferenceBytes) {
      throw new ApiError({
        status: 413,
        code: "payload_too_large",
        message: "Файл референса больше 10 МБ",
      });
    }
    const reference: Reference = {
      id: nextMockId(ctx.db, "reference"),
      project_id: project.id,
      filename: file.name || "reference",
      content_type: file.type,
      size_bytes: file.size,
      sha256: sha256Placeholder,
      created_at: now,
    };
    created.push(reference);
  }
  ctx.db.references[project.id] = [...existing, ...created];
  return created;
}

function readFormList(form: FormData, key: string): string[] {
  return form
    .getAll(key)
    .filter((value): value is string => typeof value === "string")
    .map((value) => value.trim())
    .filter(Boolean);
}

function readFormFiles(form: FormData, key: string): File[] {
  return form.getAll(key).filter((value): value is File => value instanceof File);
}

function generationOutcome(prompt: string): {
  outcome: "succeeded" | "partial" | "failed";
  errorCode: string | null;
  errorMessage: string | null;
} {
  const lower = prompt.toLowerCase();
  if (lower.includes("ошибк") || lower.includes("error") || lower.includes("fail")) {
    return {
      outcome: "failed",
      errorCode: "llm_unavailable",
      errorMessage: "LLM недоступна: проверьте ключ и подключение.",
    };
  }
  if (lower.includes("частичн") || lower.includes("partial")) {
    return {
      outcome: "partial",
      errorCode: "partial_response",
      errorMessage: "Ответ LLM неполный: не хватает секций.",
    };
  }
  return { outcome: "succeeded", errorCode: null, errorMessage: null };
}

function createRun(
  ctx: MockContext,
  project: Project,
  prompt: string,
  referenceIds: string[],
  referencesCount: number,
  parent: { id: string; attempt: number } | null,
) {
  checkLimit(ctx, project.workspace_id, "generations");
  const subscription = ctx.db.subscriptions[project.workspace_id];
  if (subscription) {
    subscription.usage.generations += 1;
  }
  const outcome = generationOutcome(prompt);
  const record = {
    id: nextMockId(ctx.db, "run"),
    project_id: project.id,
    workspace_id: project.workspace_id,
    prompt,
    reference_ids: referenceIds,
    references_count: referencesCount,
    started_at_ms: Date.now(),
    stage_duration_ms: stageDurationMs,
    outcome: outcome.outcome,
    error_code: outcome.errorCode,
    error_message: outcome.errorMessage,
    attempt: parent ? parent.attempt + 1 : 1,
    parent_run_id: parent?.id ?? null,
    spec_version: null,
    applied: false,
  };
  ctx.db.runs.push(record);
  project.updated_at = new Date().toISOString();
  return record;
}

function latestSpec(ctx: MockContext, projectId: string): SpecRecord | null {
  const records = ctx.db.specs[projectId] ?? [];
  return records.length > 0 ? (records[records.length - 1] ?? null) : null;
}

function addSpecVersion(
  ctx: MockContext,
  project: Project,
  content: Record<string, unknown>,
  openspec: Record<string, unknown> | null,
): SpecRecord {
  const records = ctx.db.specs[project.id] ?? [];
  const latest = records[records.length - 1];
  const now = new Date().toISOString();
  const record: SpecRecord = {
    id: nextMockId(ctx.db, "spec"),
    workspace_id: project.workspace_id,
    project_id: project.id,
    version: (latest?.version ?? 0) + 1,
    content,
    openspec,
    created_at: now,
    updated_at: now,
  };
  ctx.db.specs[project.id] = [...records, record];
  project.updated_at = now;
  return record;
}

export const projectRoutes: MockRoute[] = [
  {
    method: "GET",
    pattern: /^\/projects$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      const items = ctx.db.projects
        .filter((project) => project.workspace_id === workspace.id)
        .sort((left, right) => right.created_at.localeCompare(left.created_at));
      return { data: items, next_cursor: null };
    },
  },
  {
    method: "POST",
    pattern: /^\/projects$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin", "editor"]);
      const body = requireBody<ProjectCreateRequest>(ctx);
      const name = typeof body.name === "string" ? body.name.trim() : "";
      if (!name || name.length > 160) {
        throw validationError({ name: "Название проекта от 1 до 160 символов" });
      }
      const description =
        typeof body.description === "string" ? body.description.trim().slice(0, 4000) : null;
      checkLimit(ctx, workspace.id, "projects");
      const now = new Date().toISOString();
      const project: Project = {
        id: nextMockId(ctx.db, "project"),
        workspace_id: workspace.id,
        name,
        description: description || null,
        created_by_user_id: ctx.db.currentUserId,
        created_at: now,
        updated_at: now,
      };
      ctx.db.projects.push(project);
      ctx.db.projectPresets[project.id] = "builtin:saas-modern";
      const subscription = ctx.db.subscriptions[workspace.id];
      if (subscription) {
        subscription.usage.projects += 1;
      }
      return project;
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)$/,
    handle: (ctx) => findProject(ctx, ctx.params[0] ?? ""),
  },
  {
    method: "PATCH",
    pattern: /^\/projects\/([^/]+)$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const body = requireBody<ProjectUpdateRequest>(ctx);
      if (typeof body.name === "string") {
        const name = body.name.trim();
        if (!name || name.length > 160) {
          throw validationError({ name: "Название проекта от 1 до 160 символов" });
        }
        project.name = name;
      }
      if ("description" in body) {
        project.description =
          typeof body.description === "string" ? body.description.trim().slice(0, 4000) : null;
      }
      project.updated_at = new Date().toISOString();
      return project;
    },
  },
  {
    method: "DELETE",
    pattern: /^\/projects\/([^/]+)$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      ctx.db.projects = ctx.db.projects.filter((item) => item.id !== project.id);
      delete ctx.db.specs[project.id];
      delete ctx.db.references[project.id];
      delete ctx.db.projectPresets[project.id];
      const subscription = ctx.db.subscriptions[project.workspace_id];
      if (subscription) {
        subscription.usage.projects = Math.max(0, subscription.usage.projects - 1);
      }
      return null;
    },
  },
  {
    method: "POST",
    pattern: /^\/projects\/([^/]+)\/references$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const form = requireForm(ctx);
      const created = saveReferences(ctx, project, readFormFiles(form, "files"));
      return { data: created, next_cursor: null };
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)\/references$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      return { data: referenceList(ctx, project.id), next_cursor: null };
    },
  },
  {
    method: "POST",
    pattern: /^\/projects\/([^/]+)\/generations$/,
    handle: (ctx): GenerationRun => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const form = requireForm(ctx);
      const prompt = String(form.get("prompt") ?? "").trim();
      if (!prompt) {
        throw validationError({ prompt: "Промт обязателен" });
      }
      if (prompt.length > 4000) {
        throw validationError({ prompt: "Промт длиннее 4000 символов" });
      }
      const uploaded = saveReferences(ctx, project, readFormFiles(form, "files"));
      const requestedIds = readFormList(form, "reference_ids");
      const existingIds = referenceList(ctx, project.id).map((item) => item.id);
      const missing = requestedIds.filter((id) => !existingIds.includes(id));
      if (missing.length > 0) {
        throw validationError({ reference_ids: "Референс не найден" });
      }
      const ids = [...requestedIds, ...uploaded.map((item) => item.id)];
      if (ids.length > maxReferences) {
        throw validationError({ reference_ids: "Не больше 50 референсов" });
      }
      const record = createRun(ctx, project, prompt, ids, ids.length, null);
      return toGenerationRun(ctx.db, record);
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)\/generations$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      const runs = ctx.db.runs
        .filter((run) => run.project_id === project.id)
        .sort((left, right) => right.started_at_ms - left.started_at_ms);
      return { data: runs.map((run) => toGenerationRun(ctx.db, run)), next_cursor: null };
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)\/generations\/([^/]+)$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      const run = ctx.db.runs.find(
        (item) => item.id === ctx.params[1] && item.project_id === project.id,
      );
      if (!run) {
        throw notFound("Запуск не найден");
      }
      return toGenerationRun(ctx.db, run);
    },
  },
  {
    method: "POST",
    pattern: /^\/projects\/([^/]+)\/generations\/([^/]+)\/retry$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const original = ctx.db.runs.find(
        (item) => item.id === ctx.params[1] && item.project_id === project.id,
      );
      if (!original) {
        throw notFound("Запуск не найден");
      }
      const current = toGenerationRun(ctx.db, original);
      if (current.status === "queued" || current.status === "running") {
        throw new ApiError({ status: 409, code: "conflict", message: "Запуск ещё выполняется" });
      }
      const record = createRun(
        ctx,
        project,
        original.prompt ?? "",
        [...original.reference_ids],
        original.references_count,
        { id: original.id, attempt: original.attempt },
      );
      return toGenerationRun(ctx.db, record);
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)\/spec$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      const versionParam = queryString(ctx, "version");
      const records = ctx.db.specs[project.id] ?? [];
      if (records.length === 0) {
        throw notFound("Спека не найдена");
      }
      if (versionParam) {
        const version = Number.parseInt(versionParam, 10);
        const found = records.find((item) => item.version === version);
        if (!found) {
          throw notFound("Версия спеки не найдена");
        }
        return found;
      }
      const latest = records[records.length - 1];
      if (!latest) {
        throw notFound("Спека не найдена");
      }
      return latest;
    },
  },
  {
    method: "PATCH",
    pattern: /^\/projects\/([^/]+)\/spec$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const body = requireBody<{ version: number; patch: JsonPatch }>(ctx);
      const latest = latestSpec(ctx, project.id);
      if (!latest) {
        throw notFound("Спека не найдена");
      }
      if (body.version !== latest.version) {
        throw new ApiError({
          status: 409,
          code: "conflict",
          message: "Версия спеки устарела",
          details: { current_version: latest.version },
        });
      }
      if (!Array.isArray(body.patch) || body.patch.length === 0) {
        throw validationError({ patch: "Нужна хотя бы одна операция" });
      }
      let candidate: unknown;
      try {
        candidate = applyJsonPatch(latest.content, body.patch);
      } catch (error) {
        throw new ApiError({
          status: 422,
          code: "validation_failed",
          message: "Патч не применён",
          details: {
            errors: [
              {
                path: "",
                code: "invalid_patch",
                message: error instanceof Error ? error.message : "Ошибка патча",
              },
            ],
          },
        });
      }
      const parsed = designSystemSpecSchema.safeParse(candidate);
      if (!parsed.success) {
        throw new ApiError({
          status: 422,
          code: "validation_failed",
          message: "Спека не прошла валидацию",
          details: {
            errors: parsed.error.issues.map((issue) => ({
              path: issue.path.join("."),
              code: issue.code,
              message: issue.message,
            })),
          },
        });
      }
      return addSpecVersion(
        ctx,
        project,
        parsed.data as unknown as Record<string, unknown>,
        latest.openspec,
      );
    },
  },
  {
    method: "POST",
    pattern: /^\/projects\/([^/]+)\/preset$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const body = requireBody<{ preset_id: string }>(ctx);
      const preset = ctx.db.presets.find((item) => item.id === body.preset_id);
      if (!preset) {
        throw notFound("Пресет не найден");
      }
      const content = structuredClone(preset.content) as { meta?: Record<string, unknown> };
      if (content.meta) {
        content.meta.name = project.name;
      }
      const parsed = designSystemSpecSchema.safeParse(content);
      if (!parsed.success) {
        throw validationError({ preset_id: "Спека пресета не прошла валидацию" });
      }
      ctx.db.projectPresets[project.id] = preset.id;
      const record = addSpecVersion(
        ctx,
        project,
        parsed.data as unknown as Record<string, unknown>,
        null,
      );
      return {
        id: record.id,
        project_id: record.project_id,
        version: record.version,
        content: record.content,
        openspec: record.openspec,
        created_at: record.created_at,
        updated_at: record.updated_at,
      };
    },
  },
  {
    method: "POST",
    pattern: /^\/projects\/([^/]+)\/exports$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const spec = latestSpec(ctx, project.id);
      if (!spec) {
        throw notFound("Спека не найдена");
      }
      const exportId = nextMockId(ctx.db, "export");
      const job: ExportJob = {
        id: exportId,
        project_id: project.id,
        spec_id: spec.id,
        spec_version: spec.version,
        incomplete: false,
        missing_components: [],
        issues: [],
        manifest: {
          generator: "UI Forge",
          format: "react-astro",
          files: ["README.md", "design-system.json", "manifest.json"],
        },
        size_bytes: 2048,
        sha256: sha256Placeholder,
        created_at: new Date().toISOString(),
        download_url: `/api/v1/projects/${project.id}/exports/${exportId}/download`,
      };
      const blob = new Blob([JSON.stringify(job.manifest)], { type: "application/zip" });
      const entry: MockExport = { job, blob };
      ctx.db.exports[exportId] = entry;
      return job;
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)\/exports\/([^/]+)$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      const entry = ctx.db.exports[ctx.params[1] ?? ""];
      if (!entry || entry.job.project_id !== project.id) {
        throw notFound("Экспорт не найден");
      }
      return entry.job;
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)\/exports\/([^/]+)\/download$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0] ?? "");
      const entry = ctx.db.exports[ctx.params[1] ?? ""];
      if (!entry || entry.job.project_id !== project.id) {
        throw notFound("Экспорт не найден");
      }
      return entry.blob;
    },
  },
];
