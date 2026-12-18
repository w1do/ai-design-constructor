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
  invalid_credentials: ru.errors.invalid_credentials,
  invalid_refresh_token: ru.errors.invalid_refresh_token,
  csrf_failed: ru.errors.csrf_failed,
  forbidden: ru.errors.forbidden,
  not_found: ru.errors.not_found,
  conflict: ru.errors.conflict,
  already_member: ru.errors.already_member,
  last_admin: ru.errors.last_admin,
  idempotency_conflict: ru.errors.idempotency_conflict,
  invitation_invalid: ru.errors.invitation_invalid,
  invitation_expired: ru.errors.invitation_expired,
  llm_not_configured: ru.errors.llm_not_configured,
  llm_unavailable: ru.errors.llm_unavailable,
  build_failed: ru.errors.build_failed,
  rate_limited: ru.errors.rate_limited,
  payload_too_large: ru.errors.payload_too_large,
  plan_required: ru.errors.plan_required,
  workspace_required: ru.errors.workspace_required,
  internal_error: ru.errors.internal_error,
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

export function isUpgradeError(error: unknown): boolean {
  const code = apiErrorCode(error);
  return code === "limit_exceeded" || code === "plan_required";
}

export function conflictVersion(error: unknown): number | null {
  if (!(error instanceof ApiError) || error.code !== "conflict") {
    return null;
  }
  const details = error.details;
  if (details && typeof details === "object" && "current_version" in details) {
    const value = (details as { current_version: unknown }).current_version;
    return typeof value === "number" ? value : null;
  }
  return null;
}
