import { designSystemSpecSchema } from "@/shared/spec/schema";
import { ApiError } from "../../errors";
import type {
  CreateProjectRequest,
  ExportJob,
  ExportRequest,
  GenerationRun,
  Project,
  ProjectDetail,
  SpecRecord,
  StartGenerationRequest,
  UpdateSpecRequest,
} from "../../types";
import {
  requireBody,
  requireRole,
  requireWorkspace,
  validationError,
  type MockContext,
  type MockRoute,
} from "../context";
import { nextMockId } from "../db";
import { toGenerationRun } from "../runs";
import type { RunRecord } from "../seed";

const exportFormats = ["react", "astro", "tailwind"] as const;
const referenceLimit = 50;
const stageDurationMs = 1800;

function findProject(ctx: MockContext, projectId: string): Project {
  const workspace = requireWorkspace(ctx);
  const project = ctx.db.projects.find(
    (item) => item.id === projectId && item.workspaceId === workspace.id,
  );
  if (!project) {
    throw new ApiError({ status: 404, code: "not_found", message: "Project not found" });
  }
  return project;
}

function findPreset(ctx: MockContext, presetId: string) {
  const preset = ctx.db.presets.find((item) => item.id === presetId);
  if (!preset) {
    throw validationError({ presetId: "Шаблон не найден" });
  }
  return preset;
}

function syncWorkspaceRuns(ctx: MockContext, workspaceId: string): void {
  const now = Date.now();
  for (const run of ctx.db.runs) {
    if (run.workspaceId === workspaceId) {
      toGenerationRun(ctx.db, run, now);
    }
  }
}

function assertGenerationLimit(ctx: MockContext, workspaceId: string): void {
  const subscription = ctx.db.subscriptions[workspaceId];
  const plan = ctx.db.plans.find((item) => item.code === subscription.plan);
  if (!plan) {
    return;
  }
  if (subscription.usage.generations >= plan.limits.generationsPerMonth) {
    throw new ApiError({
      status: 409,
      code: "limit_exceeded",
      message: "Generation limit reached",
      details: { limit: "generations", plan: plan.code },
    });
  }
}

function generateRun(
  ctx: MockContext,
  project: Project,
  body: StartGenerationRequest,
): GenerationRun {
  if (typeof body.prompt !== "string" || body.prompt.trim().length < 4) {
    throw validationError({ prompt: "Опишите задачу" });
  }
  findPreset(ctx, body.presetId);
  if (
    typeof body.referenceCount !== "number" ||
    !Number.isInteger(body.referenceCount) ||
    body.referenceCount < 0
  ) {
    throw validationError({ referenceCount: "Некорректное число референсов" });
  }
  if (body.referenceCount > referenceLimit) {
    throw validationError({ referenceCount: "Не больше 50 референсов" });
  }
  assertGenerationLimit(ctx, project.workspaceId);
  const lowerPrompt = body.prompt.toLowerCase();
  const outcome: RunRecord["outcome"] = lowerPrompt.includes("частичн")
    ? "partial"
    : lowerPrompt.includes("ошибк")
      ? "error"
      : "succeeded";
  const now = Date.now();
  const run: RunRecord = {
    id: nextMockId(ctx.db, "run"),
    projectId: project.id,
    workspaceId: project.workspaceId,
    prompt: body.prompt.trim(),
    presetId: body.presetId,
    startedAt: now,
    stageDurationMs,
    outcome,
    error: outcome === "error" ? "LLM не ответила. Попробуйте повторить генерацию." : null,
  };
  ctx.db.runs.push(run);
  project.status = "generating";
  project.presetId = body.presetId;
  project.updatedAt = new Date(now).toISOString();
  const preset = findPreset(ctx, body.presetId);
  const current = ctx.db.specs[project.id];
  const spec = structuredClone(preset.spec);
  spec.meta.name = project.name;
  ctx.db.specs[project.id] = {
    id: current?.id ?? `spec-${project.id}`,
    projectId: project.id,
    version: (current?.version ?? 0) + 1,
    spec,
    updatedAt: new Date(now).toISOString(),
  };
  const subscription = ctx.db.subscriptions[project.workspaceId];
  subscription.usage.generations += 1;
  return toGenerationRun(ctx.db, run, now);
}

function latestRun(ctx: MockContext, workspaceId: string): GenerationRun | null {
  const runs = ctx.db.runs
    .filter((run) => run.workspaceId === workspaceId)
    .sort((left, right) => right.startedAt - left.startedAt);
  const latest = runs[0];
  return latest ? toGenerationRun(ctx.db, latest) : null;
}

function createExport(ctx: MockContext, project: Project): ExportJob {
  const body = requireBody<ExportRequest>(ctx);
  if (!exportFormats.includes(body.format)) {
    throw validationError({ format: "Неизвестный формат экспорта" });
  }
  const parsed = designSystemSpecSchema.safeParse(body.spec);
  if (!parsed.success) {
    throw validationError({ spec: "Спека не прошла проверку" });
  }
  const preset = ctx.db.presets.find((item) => item.id === project.presetId) ?? ctx.db.presets[0];
  const required = preset ? preset.spec.components.map((component) => component.id) : [];
  const present = new Set(parsed.data.components.map((component) => component.id));
  const missing = required.filter((id) => !present.has(id));
  const job: ExportJob = {
    id: nextMockId(ctx.db, "exp"),
    projectId: project.id,
    format: body.format,
    status: missing.length > 0 ? "incomplete" : "ready",
    missingComponents: missing,
    createdAt: new Date().toISOString(),
  };
  ctx.db.exports.push(job);
  return job;
}

export const projectRoutes: MockRoute[] = [
  {
    method: "GET",
    pattern: /^\/projects$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      syncWorkspaceRuns(ctx, workspace.id);
      return ctx.db.projects
        .filter((project) => project.workspaceId === workspace.id)
        .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
    },
  },
  {
    method: "POST",
    pattern: /^\/projects$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      requireRole(workspace, ["admin", "editor"]);
      const body = requireBody<CreateProjectRequest>(ctx);
      const name = typeof body.name === "string" ? body.name.trim() : "";
      if (name.length < 2 || name.length > 80) {
        throw validationError({ name: "Название от 2 до 80 символов" });
      }
      const preset = findPreset(ctx, body.presetId);
      const subscription = ctx.db.subscriptions[workspace.id];
      const plan = ctx.db.plans.find((item) => item.code === subscription.plan);
      if (plan && subscription.usage.projects >= plan.limits.projects) {
        throw new ApiError({
          status: 409,
          code: "limit_exceeded",
          message: "Project limit reached",
          details: { limit: "projects", plan: plan.code },
        });
      }
      const now = new Date().toISOString();
      const project: Project = {
        id: nextMockId(ctx.db, "prj"),
        workspaceId: workspace.id,
        name,
        description: typeof body.prompt === "string" ? body.prompt.trim().slice(0, 200) : "",
        presetId: preset.id,
        status: "draft",
        createdAt: now,
        updatedAt: now,
      };
      ctx.db.projects.push(project);
      const spec = structuredClone(preset.spec);
      spec.meta.name = name;
      ctx.db.specs[project.id] = {
        id: `spec-${project.id}`,
        projectId: project.id,
        version: 1,
        spec,
        updatedAt: now,
      };
      subscription.usage.projects += 1;
      return project;
    },
  },
  {
    method: "GET",
    pattern: /^\/projects\/([^/]+)$/,
    handle: (ctx): ProjectDetail => {
      const project = findProject(ctx, ctx.params[0]);
      const now = Date.now();
      for (const run of ctx.db.runs) {
        if (run.projectId === project.id) {
          toGenerationRun(ctx.db, run, now);
        }
      }
      const spec = ctx.db.specs[project.id];
      if (!spec) {
        throw new ApiError({ status: 404, code: "not_found", message: "Spec not found" });
      }
      return { project, spec };
    },
  },
  {
    method: "PATCH",
    pattern: /^\/projects\/([^/]+)\/spec$/,
    handle: (ctx): SpecRecord => {
      const project = findProject(ctx, ctx.params[0]);
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      const body = requireBody<UpdateSpecRequest>(ctx);
      const parsed = designSystemSpecSchema.safeParse(body.spec);
      if (!parsed.success) {
        throw validationError({ spec: "Спека не прошла проверку схемы" });
      }
      const current = ctx.db.specs[project.id];
      const now = new Date().toISOString();
      const record: SpecRecord = {
        id: current?.id ?? `spec-${project.id}`,
        projectId: project.id,
        version: (current?.version ?? 0) + 1,
        spec: parsed.data,
        updatedAt: now,
      };
      ctx.db.specs[project.id] = record;
      project.updatedAt = now;
      return record;
    },
  },
  {
    method: "GET",
    pattern: /^\/generations\/latest$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      syncWorkspaceRuns(ctx, workspace.id);
      return latestRun(ctx, workspace.id);
    },
  },
  {
    method: "POST",
    pattern: /^\/projects\/([^/]+)\/generations$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0]);
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      return generateRun(ctx, project, requireBody<StartGenerationRequest>(ctx));
    },
  },
  {
    method: "GET",
    pattern: /^\/generations\/([^/]+)$/,
    handle: (ctx) => {
      const workspace = requireWorkspace(ctx);
      const run = ctx.db.runs.find(
        (item) => item.id === ctx.params[0] && item.workspaceId === workspace.id,
      );
      if (!run) {
        throw new ApiError({ status: 404, code: "not_found", message: "Run not found" });
      }
      return toGenerationRun(ctx.db, run);
    },
  },
  {
    method: "POST",
    pattern: /^\/projects\/([^/]+)\/exports$/,
    handle: (ctx) => {
      const project = findProject(ctx, ctx.params[0]);
      requireRole(requireWorkspace(ctx), ["admin", "editor"]);
      return createExport(ctx, project);
    },
  },
];
