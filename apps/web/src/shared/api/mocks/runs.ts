import type { GenerationRun } from "../types";
import type { MockDb } from "./db";
import type { RunRecord } from "./seed";

const stageNames = [
  "analyze_request",
  "build_design_system",
  "fetch_assets",
  "checklist",
  "generate_components",
] as const;

const failureMessages: Record<string, string> = {
  llm_not_configured: "LLM не настроена на сервере: задайте ключ.",
  llm_unavailable: "LLM недоступна: проверьте ключ и подключение.",
  partial_response: "Ответ LLM неполный: не хватает секций.",
};

function terminalStatus(record: RunRecord): "succeeded" | "partial" | "failed" {
  return record.outcome;
}

function currentStage(record: RunRecord, elapsed: number): string | null {
  const index = Math.floor(elapsed / record.stage_duration_ms);
  if (index < 0) {
    return null;
  }
  if (index >= stageNames.length) {
    return stageNames[stageNames.length - 1];
  }
  return stageNames[index];
}

export function computeRunSnapshot(
  db: MockDb,
  record: RunRecord,
  now = Date.now(),
): { status: string; stage: string | null; started_at: string | null; finished_at: string | null } {
  const elapsed = Math.max(0, now - record.started_at_ms);
  const totalDuration = record.stage_duration_ms * stageNames.length;
  if (elapsed < 200) {
    return {
      status: "queued",
      stage: null,
      started_at: null,
      finished_at: null,
    };
  }
  if (elapsed < totalDuration) {
    return {
      status: "running",
      stage: currentStage(record, elapsed),
      started_at: new Date(record.started_at_ms).toISOString(),
      finished_at: null,
    };
  }
  if (record.outcome === "succeeded" && !record.applied) {
    record.applied = true;
    applyRunSpec(db, record);
  }
  return {
    status: terminalStatus(record),
    stage: stageNames[stageNames.length - 1],
    started_at: new Date(record.started_at_ms).toISOString(),
    finished_at: new Date(record.started_at_ms + totalDuration).toISOString(),
  };
}

function applyRunSpec(db: MockDb, record: RunRecord): void {
  const project = db.projects.find((item) => item.id === record.project_id);
  if (!project) {
    return;
  }
  const presetId = db.projectPresets[project.id] ?? "builtin:saas-modern";
  const preset = db.presets.find((item) => item.id === presetId) ?? db.presets[0];
  if (!preset) {
    return;
  }
  const content = structuredClone(preset.content) as { meta?: Record<string, unknown> };
  if (content.meta) {
    content.meta.name = project.name;
  }
  const existing = db.specs[project.id] ?? [];
  const latest = existing[existing.length - 1];
  const version = (latest?.version ?? 0) + 1;
  const now = new Date().toISOString();
  const recordSpec = {
    id: nextSpecId(db),
    workspace_id: project.workspace_id,
    project_id: project.id,
    version,
    content,
    openspec: null,
    created_at: now,
    updated_at: now,
  };
  db.specs[project.id] = [...existing, recordSpec];
  record.spec_version = version;
  project.updated_at = now;
}

let specIdCounter = 0;

function nextSpecId(db: MockDb): string {
  specIdCounter += 1;
  const counter = (db.nextId + specIdCounter).toString(16).padStart(12, "0");
  return `e0000000-0000-4000-8000-${counter}`;
}

export function toGenerationRun(db: MockDb, record: RunRecord, now = Date.now()): GenerationRun {
  const snapshot = computeRunSnapshot(db, record, now);
  const errorCode =
    snapshot.status === "failed"
      ? record.error_code
      : snapshot.status === "partial"
        ? record.error_code
        : null;
  return {
    id: record.id,
    project_id: record.project_id,
    status: snapshot.status,
    stage: snapshot.stage,
    prompt: record.prompt,
    reference_ids: [...record.reference_ids],
    references_count: record.references_count,
    references_analysis: null,
    spec_version: record.spec_version,
    attempt: record.attempt,
    parent_run_id: record.parent_run_id,
    error_code: errorCode,
    error_message:
      snapshot.status === "failed" || snapshot.status === "partial"
        ? (record.error_message ?? failureMessages[record.error_code ?? ""] ?? "Ошибка генерации")
        : null,
    created_at: new Date(record.started_at_ms).toISOString(),
    started_at: snapshot.started_at,
    finished_at: snapshot.finished_at,
  };
}
