import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

interface WorkspaceState {
  activeWorkspaceId: string | null;
  setActiveWorkspace: (workspaceId: string) => void;
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set) => ({
      activeWorkspaceId: null,
      setActiveWorkspace: (activeWorkspaceId) => set({ activeWorkspaceId }),
    }),
    {
      name: "ui-forge-workspace",
      storage: createJSONStorage(() => {
        if (typeof window === "undefined") {
          throw new Error("Storage is unavailable on the server");
        }
        return window.localStorage;
      }),
      partialize: (state) => ({ activeWorkspaceId: state.activeWorkspaceId }),
    },
  ),
);
