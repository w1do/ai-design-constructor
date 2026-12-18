import type { components } from "./generated";

type Schemas = components["schemas"];

export type User = Schemas["UserResponse"];
export type Workspace = Schemas["WorkspaceResponse"];
export type WorkspaceRole = Schemas["MembershipRole"];
export type WorkspaceCreateRequest = Schemas["WorkspaceCreateRequest"];
export type WorkspaceUpdateRequest = Schemas["WorkspaceUpdateRequest"];
export type Member = Schemas["MemberResponse"];
export type Invitation = Schemas["InvitationResponse"];
export type InvitationCreated = Schemas["InvitationCreatedResponse"];
export type InvitationCreateRequest = Schemas["InvitationCreateRequest"];
export type InvitationAcceptRequest = Schemas["InvitationAcceptRequest"];
export type InvitationAcceptResponse = Schemas["InvitationAcceptResponse"];
export type Branding = Schemas["BrandingResponse"];
export type BrandingUpdate = Schemas["BrandingUpdateRequest"];
export type Project = Schemas["ProjectResponse"];
export type ProjectCreateRequest = Schemas["ProjectCreateRequest"];
export type ProjectUpdateRequest = Schemas["ProjectUpdateRequest"];
export type SpecRecord = Schemas["SpecResponse"];
export type SpecPatchRequest = Schemas["SpecPatchRequest"];
export type Reference = Schemas["ReferenceResponse"];
export type GenerationRun = Schemas["GenerationRunResponse"];
export type PresetSummary = Schemas["PresetSummaryResponse"];
export type PresetDetail = Schemas["PresetResponse"];
export type PresetCreateRequest = Schemas["PresetCreateRequest"];
export type PresetApplyRequest = Schemas["PresetApplyRequest"];
export type PresetApplyResponse = Schemas["PresetApplyResponse"];
export type ExportJob = Schemas["ExportResponse"];
export type Plan = Schemas["PlanResponse"];
export type PlanLimits = Schemas["PlanLimitsResponse"];
export type Subscription = Schemas["SubscriptionResponse"];
export type Usage = Schemas["UsageResponse"];
export type Payment = Schemas["PaymentResponse"];
export type CheckoutRequest = Schemas["CheckoutRequest"];
export type CheckoutResult = Schemas["CheckoutResponse"];
export type LlmCheckResult = Schemas["LlmCheckResponse"];
export type LoginRequest = Schemas["LoginRequest"];
export type RegisterRequest = Schemas["RegisterRequest"];
export type RegisterResponse = Schemas["RegisterResponse"];
export type TokenResponse = Schemas["TokenResponse"];
export type LogoutResponse = Schemas["LogoutResponse"];
export type PlanCode = "free" | "pro" | "studio";
export type ExportFormat = "react" | "astro" | "tailwind";
export type ListPayload<T> = {
  data: T[];
  next_cursor?: string | null;
};
export type LlmErrorCode = "llm_not_configured" | "llm_unavailable";

export interface ChecklistDefect {
  component: string;
  check: string;
  message: string;
}

export interface ChecklistComponent {
  component: string;
  score: number;
  passed: boolean;
  checks: Record<string, boolean>;
  defects: ChecklistDefect[];
  needs_manual_work: boolean;
}

export interface ChecklistAutofix {
  component: string;
  check: string;
  action: string;
}

export interface ChecklistReport {
  components: ChecklistComponent[];
  score: number;
  passed: boolean;
  pass_score: number;
  autofixed?: ChecklistAutofix[];
}

export interface AssetDegradation {
  component: string;
  kind: string;
  reason: string;
  fallback: string;
}

export interface AssetsReport {
  requested: number;
  resolved: number;
  degraded: AssetDegradation[];
  mcp_available: boolean;
}
