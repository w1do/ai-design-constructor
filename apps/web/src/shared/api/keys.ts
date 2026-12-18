export const queryKeys = {
  me: () => ["me"] as const,
  workspaces: () => ["workspaces"] as const,
  members: (workspaceId: string) => ["workspaces", workspaceId, "members"] as const,
  invitations: (workspaceId: string) => ["workspaces", workspaceId, "invitations"] as const,
  branding: (workspaceId: string) => ["workspaces", workspaceId, "branding"] as const,
  brandingLogo: (workspaceId: string) => ["workspaces", workspaceId, "branding", "logo"] as const,
  subscription: (workspaceId: string) => ["workspaces", workspaceId, "subscription"] as const,
  payments: (workspaceId: string) => ["workspaces", workspaceId, "payments"] as const,
  projects: (workspaceId: string) => ["workspaces", workspaceId, "projects"] as const,
  project: (workspaceId: string, projectId: string) =>
    ["workspaces", workspaceId, "projects", projectId] as const,
  projectSpec: (workspaceId: string, projectId: string) =>
    ["workspaces", workspaceId, "projects", projectId, "spec"] as const,
  references: (workspaceId: string, projectId: string) =>
    ["workspaces", workspaceId, "projects", projectId, "references"] as const,
  generations: (workspaceId: string, projectId: string) =>
    ["workspaces", workspaceId, "projects", projectId, "generations"] as const,
  run: (workspaceId: string, projectId: string, runId: string) =>
    ["workspaces", workspaceId, "projects", projectId, "generations", runId] as const,
  presets: (params: unknown) => ["presets", params] as const,
  preset: (presetId: string) => ["presets", "detail", presetId] as const,
  plans: () => ["plans"] as const,
  llmStatus: () => ["llm", "status"] as const,
};
