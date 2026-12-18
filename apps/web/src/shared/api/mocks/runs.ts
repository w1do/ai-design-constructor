import type { GenerationRun, GenerationStage, GenerationStatus } from "../types";
import type { MockDb } from "./db";
import type { RunRecord } from "./seed";

const stageIds = ["analyze", "design-system", "components"] as const;

function stagesFor(status: GenerationStatus): GenerationStage[] {
  if (status === "succeeded" || status === "partial") {
    return stageIds.map((id) => ({ id, status: "done" }));
  }
  if (status === "error") {
    return [
      { id: "analyze", status: "done" },
      { id: "design-system", status: "done" },
      { id: "components", status: "error" },
    ];
  }
  return stageIds.map((id) => ({ id, status: "pending" }));
}

export function computeRunStatus(record: RunRecord, now: number): GenerationStatus {
  const elapsed = Math.max(0, now - record.startedAt);
  const activeIndex = Math.floor(elapsed / record.stageDurationMs);
  if (activeIndex >= stageIds.length) {
    return record.outcome === "error"
      ? "error"
      : record.outcome === "partial"
        ? "partial"
        : "succeeded";
  }
  return activeIndex === 0 && elapsed < 200 ? "queued" : "running";
}

function stagesForRun(record: RunRecord, status: GenerationStatus, now: number): GenerationStage[] {
  if (status === "running" || status === "queued") {
    const activeIndex = Math.floor(Math.max(0, now - record.startedAt) / record.stageDurationMs);
    return stageIds.map((id, index) => ({
      id,
      status: index < activeIndex ? "done" : index === activeIndex ? "active" : "pending",
    }));
  }
  return stagesFor(status);
}

export function syncProjectForRun(
  db: MockDb,
  record: RunRecord,
  status: GenerationStatus,
  now: number,
): void {
  const project = db.projects.find((item) => item.id === record.projectId);
  if (!project) {
    return;
  }
  if (status === "succeeded" || status === "partial") {
    project.status = "ready";
    project.updatedAt = new Date(now).toISOString();
  } else if (status === "error") {
    project.status = "error";
    project.updatedAt = new Date(now).toISOString();
  }
}

export function toGenerationRun(db: MockDb, record: RunRecord, now = Date.now()): GenerationRun {
  const status = computeRunStatus(record, now);
  const terminal = status === "succeeded" || status === "partial" || status === "error";
  if (terminal) {
    syncProjectForRun(db, record, status, now);
  }
  const specRecord = db.specs[record.projectId];
  const missing = status === "partial" ? ["modal", "toast"] : [];
  return {
    id: record.id,
    projectId: record.projectId,
    workspaceId: record.workspaceId,
    prompt: record.prompt,
    presetId: record.presetId,
    status,
    stages: stagesForRun(record, status, now),
    error:
      status === "error"
        ? (record.error ?? "LLM не ответила. Попробуйте повторить генерацию.")
        : null,
    missingComponents: missing,
    resultSpec: terminal && status !== "error" && specRecord ? specRecord.spec : null,
    createdAt: new Date(record.startedAt).toISOString(),
    updatedAt: new Date(now).toISOString(),
  };
}
