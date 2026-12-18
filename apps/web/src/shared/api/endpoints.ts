import { apiRequest } from "./client";
import type {
  AuthResult,
  BrandingUpdate,
  CheckoutRequest,
  CheckoutResult,
  CreateProjectRequest,
  ExportJob,
  ExportRequest,
  GenerationRun,
  Invitation,
  InviteRequest,
  LlmCheckResult,
  LlmSettings,
  LlmSettingsUpdate,
  LoginRequest,
  Membership,
  Plan,
  Preset,
  Project,
  ProjectDetail,
  RegisterRequest,
  SpecRecord,
  StartGenerationRequest,
  Subscription,
  UpdateSpecRequest,
  User,
  Workspace,
  WorkspaceRole,
  WorkspaceUpdate,
} from "./types";

export const api = {
  me: () => apiRequest<User>("/me"),
  login: (payload: LoginRequest) =>
    apiRequest<AuthResult>("/auth/login", { method: "POST", body: payload }),
  register: (payload: RegisterRequest) =>
    apiRequest<AuthResult>("/auth/register", { method: "POST", body: payload }),
  logout: () => apiRequest<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  workspaces: () => apiRequest<Workspace[]>("/workspaces"),
  updateWorkspace: (workspaceId: string, payload: WorkspaceUpdate) =>
    apiRequest<Workspace>(`/workspaces/${workspaceId}`, { method: "PATCH", body: payload }),
  updateBranding: (workspaceId: string, payload: BrandingUpdate) =>
    apiRequest<Workspace>(`/workspaces/${workspaceId}/branding`, {
      method: "PATCH",
      body: payload,
    }),
  members: (workspaceId: string) => apiRequest<Membership[]>(`/workspaces/${workspaceId}/members`),
  invitations: (workspaceId: string) =>
    apiRequest<Invitation[]>(`/workspaces/${workspaceId}/invitations`),
  invite: (workspaceId: string, payload: InviteRequest) =>
    apiRequest<Invitation>(`/workspaces/${workspaceId}/invitations`, {
      method: "POST",
      body: payload,
    }),
  updateMemberRole: (workspaceId: string, membershipId: string, role: WorkspaceRole) =>
    apiRequest<Membership>(`/workspaces/${workspaceId}/members/${membershipId}`, {
      method: "PATCH",
      body: { role },
    }),
  subscription: (workspaceId: string) =>
    apiRequest<Subscription>(`/workspaces/${workspaceId}/subscription`),
  plans: () => apiRequest<Plan[]>("/plans"),
  checkout: (workspaceId: string, payload: CheckoutRequest) =>
    apiRequest<CheckoutResult>(`/workspaces/${workspaceId}/checkout`, {
      method: "POST",
      body: payload,
    }),
  llmSettings: (workspaceId: string) =>
    apiRequest<LlmSettings>(`/workspaces/${workspaceId}/settings/llm`),
  updateLlmSettings: (workspaceId: string, payload: LlmSettingsUpdate) =>
    apiRequest<LlmSettings>(`/workspaces/${workspaceId}/settings/llm`, {
      method: "PUT",
      body: payload,
    }),
  checkLlm: (workspaceId: string) =>
    apiRequest<LlmCheckResult>(`/workspaces/${workspaceId}/settings/llm/check`, {
      method: "POST",
    }),
  projects: () => apiRequest<Project[]>("/projects"),
  project: (projectId: string) => apiRequest<ProjectDetail>(`/projects/${projectId}`),
  createProject: (payload: CreateProjectRequest) =>
    apiRequest<Project>("/projects", { method: "POST", body: payload }),
  updateSpec: (projectId: string, payload: UpdateSpecRequest) =>
    apiRequest<SpecRecord>(`/projects/${projectId}/spec`, { method: "PATCH", body: payload }),
  latestRun: () => apiRequest<GenerationRun | null>("/generations/latest"),
  run: (runId: string) => apiRequest<GenerationRun>(`/generations/${runId}`),
  startGeneration: (projectId: string, payload: StartGenerationRequest) =>
    apiRequest<GenerationRun>(`/projects/${projectId}/generations`, {
      method: "POST",
      body: payload,
    }),
  exportProject: (projectId: string, payload: ExportRequest) =>
    apiRequest<ExportJob>(`/projects/${projectId}/exports`, { method: "POST", body: payload }),
  presets: () => apiRequest<Preset[]>("/presets"),
};
