import { apiRequest, apiRequestBlob, setAccessToken } from "./client";
import type {
  Branding,
  BrandingUpdate,
  CheckoutRequest,
  CheckoutResult,
  ExportJob,
  GenerationRun,
  Invitation,
  InvitationAcceptResponse,
  InvitationCreateRequest,
  InvitationCreated,
  ListPayload,
  LlmCheckResult,
  LoginRequest,
  Member,
  Payment,
  Plan,
  PresetApplyResponse,
  PresetCreateRequest,
  PresetDetail,
  PresetSummary,
  Project,
  ProjectCreateRequest,
  ProjectUpdateRequest,
  Reference,
  RegisterRequest,
  RegisterResponse,
  SpecPatchRequest,
  SpecRecord,
  Subscription,
  TokenResponse,
  User,
  Workspace,
  WorkspaceCreateRequest,
  WorkspaceRole,
  WorkspaceUpdateRequest,
} from "./types";

export interface PresetQuery {
  search?: string;
  tags?: string[];
  projectType?: string;
  match?: "any" | "all";
}

export interface StartGenerationInput {
  prompt: string;
  files?: File[];
  referenceIds?: string[];
}

function listData<T>(payload: ListPayload<T>): T[] {
  return payload.data;
}

export const api = {
  register: (payload: RegisterRequest) =>
    apiRequest<RegisterResponse>("/auth/register", {
      method: "POST",
      body: payload,
      skipAuth: true,
      skipRefresh: true,
    }),
  login: async (payload: LoginRequest) => {
    const tokens = await apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: payload,
      skipAuth: true,
      skipRefresh: true,
    });
    setAccessToken(tokens.access_token);
    return tokens;
  },
  logout: async () => {
    const result = await apiRequest<{ status: string }>("/auth/logout", {
      method: "POST",
      skipRefresh: true,
    });
    setAccessToken(null);
    return result;
  },
  me: () => apiRequest<User>("/auth/me"),
  workspaces: async () =>
    listData(await apiRequest<ListPayload<Workspace>>("/workspaces", { query: { limit: 100 } })),
  createWorkspace: (payload: WorkspaceCreateRequest) =>
    apiRequest<Workspace>("/workspaces", { method: "POST", body: payload }),
  currentWorkspace: () => apiRequest<Workspace>("/workspaces/current"),
  updateWorkspace: (payload: WorkspaceUpdateRequest) =>
    apiRequest<Workspace>("/workspaces/current", { method: "PATCH", body: payload }),
  members: async () =>
    listData(
      await apiRequest<ListPayload<Member>>("/workspaces/current/members", {
        query: { limit: 100 },
      }),
    ),
  updateMemberRole: (userId: string, role: WorkspaceRole) =>
    apiRequest<Member>(`/workspaces/current/members/${encodeURIComponent(userId)}`, {
      method: "PATCH",
      body: { role },
    }),
  removeMember: (userId: string) =>
    apiRequest<void>(`/workspaces/current/members/${encodeURIComponent(userId)}`, {
      method: "DELETE",
    }),
  invitations: async () =>
    listData(
      await apiRequest<ListPayload<Invitation>>("/workspaces/current/invitations", {
        query: { limit: 100 },
      }),
    ),
  invite: (payload: InvitationCreateRequest) =>
    apiRequest<InvitationCreated>("/workspaces/current/invitations", {
      method: "POST",
      body: payload,
    }),
  acceptInvitation: (token: string) =>
    apiRequest<InvitationAcceptResponse>("/invitations/accept", {
      method: "POST",
      body: { token },
    }),
  branding: () => apiRequest<Branding>("/workspaces/current/branding"),
  updateBranding: (payload: BrandingUpdate) =>
    apiRequest<Branding>("/workspaces/current/branding", { method: "PATCH", body: payload }),
  uploadLogo: (file: File) => {
    const form = new FormData();
    form.append("logo", file);
    return apiRequest<Branding>("/workspaces/current/branding/logo", {
      method: "PUT",
      body: form,
    });
  },
  brandingLogo: () => apiRequestBlob("/workspaces/current/branding/logo"),
  whiteLabel: () => apiRequest<Branding>("/workspaces/current/white-label"),
  projects: async () =>
    listData(await apiRequest<ListPayload<Project>>("/projects", { query: { limit: 100 } })),
  createProject: (payload: ProjectCreateRequest) =>
    apiRequest<Project>("/projects", { method: "POST", body: payload }),
  project: (projectId: string) => apiRequest<Project>(`/projects/${encodeURIComponent(projectId)}`),
  updateProject: (projectId: string, payload: ProjectUpdateRequest) =>
    apiRequest<Project>(`/projects/${encodeURIComponent(projectId)}`, {
      method: "PATCH",
      body: payload,
    }),
  deleteProject: (projectId: string) =>
    apiRequest<void>(`/projects/${encodeURIComponent(projectId)}`, { method: "DELETE" }),
  references: async (projectId: string) =>
    listData(
      await apiRequest<ListPayload<Reference>>(
        `/projects/${encodeURIComponent(projectId)}/references`,
        { query: { limit: 100 } },
      ),
    ),
  uploadReferences: (projectId: string, files: File[]) => {
    const form = new FormData();
    for (const file of files) {
      form.append("files", file);
    }
    return apiRequest<ListPayload<Reference>>(
      `/projects/${encodeURIComponent(projectId)}/references`,
      { method: "POST", body: form },
    );
  },
  startGeneration: async (projectId: string, input: StartGenerationInput) => {
    const form = new FormData();
    form.append("prompt", input.prompt);
    for (const file of input.files ?? []) {
      form.append("files", file);
    }
    for (const referenceId of input.referenceIds ?? []) {
      form.append("reference_ids", referenceId);
    }
    return apiRequest<GenerationRun>(`/projects/${encodeURIComponent(projectId)}/generations`, {
      method: "POST",
      body: form,
    });
  },
  generation: (projectId: string, runId: string) =>
    apiRequest<GenerationRun>(
      `/projects/${encodeURIComponent(projectId)}/generations/${encodeURIComponent(runId)}`,
    ),
  generations: async (projectId: string) =>
    listData(
      await apiRequest<ListPayload<GenerationRun>>(
        `/projects/${encodeURIComponent(projectId)}/generations`,
        { query: { limit: 100 } },
      ),
    ),
  retryGeneration: (projectId: string, runId: string) =>
    apiRequest<GenerationRun>(
      `/projects/${encodeURIComponent(projectId)}/generations/${encodeURIComponent(runId)}/retry`,
      { method: "POST" },
    ),
  projectSpec: (projectId: string, version?: number) =>
    apiRequest<SpecRecord>(`/projects/${encodeURIComponent(projectId)}/spec`, {
      query: { version },
    }),
  patchSpec: (projectId: string, payload: SpecPatchRequest) =>
    apiRequest<SpecRecord>(`/projects/${encodeURIComponent(projectId)}/spec`, {
      method: "PATCH",
      body: payload,
    }),
  presets: async (params: PresetQuery = {}) =>
    listData(
      await apiRequest<ListPayload<PresetSummary>>("/presets", {
        query: {
          search: params.search,
          tags: params.tags,
          project_type: params.projectType,
          match: params.match,
          limit: 100,
        },
      }),
    ),
  preset: (presetId: string) =>
    apiRequest<PresetDetail>(`/presets/${encodeURIComponent(presetId)}`),
  createPreset: (payload: PresetCreateRequest) =>
    apiRequest<PresetDetail>("/presets", { method: "POST", body: payload }),
  applyPreset: (projectId: string, presetId: string) =>
    apiRequest<PresetApplyResponse>(`/projects/${encodeURIComponent(projectId)}/preset`, {
      method: "POST",
      body: { preset_id: presetId },
    }),
  buildExport: (projectId: string) =>
    apiRequest<ExportJob>(`/projects/${encodeURIComponent(projectId)}/exports`, {
      method: "POST",
    }),
  exportJob: (projectId: string, exportId: string) =>
    apiRequest<ExportJob>(
      `/projects/${encodeURIComponent(projectId)}/exports/${encodeURIComponent(exportId)}`,
    ),
  downloadExport: (projectId: string, exportId: string) =>
    apiRequestBlob(
      `/projects/${encodeURIComponent(projectId)}/exports/${encodeURIComponent(exportId)}/download`,
    ),
  checkLlm: () => apiRequest<LlmCheckResult>("/llm/check", { method: "POST" }),
  plans: () => apiRequest<Plan[]>("/billing/plans", { skipAuth: true }),
  subscription: () => apiRequest<Subscription>("/billing/subscription"),
  checkout: (payload: CheckoutRequest) =>
    apiRequest<CheckoutResult>("/billing/checkout", { method: "POST", body: payload }),
  payments: async () =>
    listData(
      await apiRequest<ListPayload<Payment>>("/billing/payments", { query: { limit: 100 } }),
    ),
};
