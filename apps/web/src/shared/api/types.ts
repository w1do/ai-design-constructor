import type { DesignSystemSpec } from "@/shared/spec/schema";

export type WorkspaceRole = "admin" | "editor" | "viewer";
export type PlanCode = "free" | "pro" | "studio";
export type BillingPeriod = "month" | "year";
export type ExportFormat = "react" | "astro" | "tailwind";
export type ThemePreference = "dark" | "light" | "system";

export interface User {
  id: string;
  name: string;
  email: string;
}

export interface Branding {
  logoUrl: string | null;
  name: string;
  theme: ThemePreference;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  role: WorkspaceRole;
  plan: PlanCode;
  branding: Branding;
  createdAt: string;
}

export interface BrandingUpdate {
  logoUrl?: string | null;
  name?: string;
  theme?: ThemePreference;
}

export interface WorkspaceUpdate {
  name?: string;
  branding?: BrandingUpdate;
}

export interface Membership {
  id: string;
  userId: string;
  name: string;
  email: string;
  role: WorkspaceRole;
  joinedAt: string;
}

export interface Invitation {
  id: string;
  email: string;
  role: WorkspaceRole;
  status: "pending" | "accepted" | "revoked";
  createdAt: string;
}

export interface InviteRequest {
  email: string;
  role: WorkspaceRole;
}

export interface Project {
  id: string;
  workspaceId: string;
  name: string;
  description: string;
  presetId: string;
  status: "draft" | "generating" | "ready" | "error";
  createdAt: string;
  updatedAt: string;
}

export interface SpecRecord {
  id: string;
  projectId: string;
  version: number;
  spec: DesignSystemSpec;
  updatedAt: string;
}

export interface ProjectDetail {
  project: Project;
  spec: SpecRecord;
}

export interface Preset {
  id: string;
  name: string;
  description: string;
  tags: string[];
  spec: DesignSystemSpec;
}

export type GenerationStageId = "analyze" | "design-system" | "components";
export type GenerationStageStatus = "pending" | "active" | "done" | "error";
export type GenerationStatus = "queued" | "running" | "succeeded" | "partial" | "error";

export interface GenerationStage {
  id: GenerationStageId;
  status: GenerationStageStatus;
}

export interface GenerationRun {
  id: string;
  projectId: string;
  workspaceId: string;
  prompt: string;
  presetId: string;
  status: GenerationStatus;
  stages: GenerationStage[];
  error: string | null;
  missingComponents: string[];
  resultSpec: DesignSystemSpec | null;
  createdAt: string;
  updatedAt: string;
}

export interface CreateProjectRequest {
  name: string;
  presetId: string;
  prompt?: string;
}

export interface StartGenerationRequest {
  prompt: string;
  presetId: string;
  referenceCount: number;
}

export interface UpdateSpecRequest {
  spec: DesignSystemSpec;
}

export interface ExportRequest {
  format: ExportFormat;
  includeProject: boolean;
  connectAgent: boolean;
  includeExamples: boolean;
  spec: DesignSystemSpec;
}

export interface ExportJob {
  id: string;
  projectId: string;
  format: ExportFormat;
  status: "ready" | "incomplete" | "error";
  missingComponents: string[];
  createdAt: string;
}

export interface PlanLimits {
  projects: number;
  generationsPerMonth: number;
  members: number;
  presets: number;
}

export interface Plan {
  code: PlanCode;
  name: string;
  description: string;
  monthlyPriceMinor: number;
  yearlyPriceMinor: number;
  currency: string;
  limits: PlanLimits;
  features: string[];
  whiteLabel: boolean;
  prioritySupport: boolean;
  popular: boolean;
}

export interface Usage {
  projects: number;
  generations: number;
  members: number;
  presets: number;
}

export interface Subscription {
  workspaceId: string;
  plan: PlanCode;
  period: BillingPeriod;
  status: "active" | "past_due" | "canceled";
  renewsAt: string;
  usage: Usage;
}

export interface CheckoutRequest {
  plan: PlanCode;
  period: BillingPeriod;
  simulateFailure?: boolean;
}

export interface CheckoutResult {
  subscription: Subscription;
}

export interface LlmSettings {
  provider: string;
  baseUrl: string;
  model: string;
  apiKeyMasked: string | null;
  configured: boolean;
  status: "ok" | "error" | "unknown";
  statusMessage: string | null;
  lastCheckedAt: string | null;
}

export interface LlmSettingsUpdate {
  baseUrl: string;
  model: string;
  apiKey?: string;
}

export interface LlmCheckResult {
  status: "ok" | "error";
  message: string;
  checkedAt: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  name: string;
  email: string;
  password: string;
}

export interface AuthResult {
  user: User;
}
