import type { AssetsReport, ChecklistReport } from "./types";

export function toChecklistReport(value: unknown): ChecklistReport | null {
  if (!value || typeof value !== "object") {
    return null;
  }
  return value as ChecklistReport;
}

export function toAssetsReport(value: unknown): AssetsReport | null {
  if (!value || typeof value !== "object") {
    return null;
  }
  return value as AssetsReport;
}
