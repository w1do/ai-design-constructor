import { ru } from "@/shared/config/ru";

export interface ApiErrorInit {
  status: number;
  code: string;
  message: string;
  details?: unknown;
  traceId?: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;
  readonly traceId?: string;

  constructor(init: ApiErrorInit) {
    super(init.message);
    this.name = "ApiError";
    this.status = init.status;
    this.code = init.code;
    this.details = init.details;
    this.traceId = init.traceId;
  }
}

const knownCodes: Record<string, string> = {
  network_error: ru.errors.network_error,
  validation_failed: ru.errors.validation_failed,
  payment_failed: ru.errors.payment_failed,
  limit_exceeded: ru.errors.limit_exceeded,
  unauthorized: ru.errors.unauthorized,
  forbidden: ru.errors.forbidden,
  not_found: ru.errors.not_found,
  llm_unavailable: ru.errors.llm_unavailable,
  plan_required: ru.errors.plan_required,
  workspace_required: ru.errors.workspace_required,
};

export function apiErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return knownCodes[error.code] ?? ru.errors.unknown_error;
  }
  return ru.errors.unknown_error;
}

export function apiErrorCode(error: unknown): string {
  return error instanceof ApiError ? error.code : "unknown_error";
}
