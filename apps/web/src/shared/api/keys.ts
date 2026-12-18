export const queryKeys = {
  me: () => ["me"] as const,
  workspaces: () => ["workspaces"] as const,
  members: (workspaceId: string) => ["workspaces", workspaceId, "members"] as const,
  invitations: (workspaceId: string) => ["workspaces", workspaceId, "invitations"] as const,
  subscription: (workspaceId: string) => ["workspaces", workspaceId, "subscription"] as const,
  llm: (workspaceId: string) => ["workspaces", workspaceId, "llm"] as const,
  projects: (workspaceId: string) => ["workspaces", workspaceId, "projects"] as const,
  project: (workspaceId: string, projectId: string) =>
    ["workspaces", workspaceId, "projects", projectId] as const,
  latestRun: (workspaceId: string) => ["workspaces", workspaceId, "generations", "latest"] as const,
  run: (runId: string) => ["generations", runId] as const,
  presets: () => ["presets"] as const,
  plans: () => ["plans"] as const,
};
