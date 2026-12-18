import { api } from "./endpoints";

export async function ensureWorkspace(defaultName: string): Promise<void> {
  const workspaces = await api.workspaces();
  if (workspaces.length === 0) {
    await api.createWorkspace({ name: defaultName });
  }
}
