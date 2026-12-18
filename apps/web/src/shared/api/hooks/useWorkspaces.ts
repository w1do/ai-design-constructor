"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { api } from "../endpoints";
import { queryKeys } from "../keys";
import type { BrandingUpdate, InviteRequest, WorkspaceRole } from "../types";

export function useCurrentUser() {
  return useQuery({ queryKey: queryKeys.me(), queryFn: api.me });
}

export function useWorkspaces() {
  return useQuery({ queryKey: queryKeys.workspaces(), queryFn: api.workspaces });
}

export function useActiveWorkspace() {
  const activeWorkspaceId = useWorkspaceStore((state) => state.activeWorkspaceId);
  const setActiveWorkspace = useWorkspaceStore((state) => state.setActiveWorkspace);
  const workspacesQuery = useWorkspaces();
  const workspaces = workspacesQuery.data ?? [];
  const workspace =
    workspaces.find((item) => item.id === activeWorkspaceId) ?? workspaces[0] ?? null;
  useEffect(() => {
    if (workspace && workspace.id !== activeWorkspaceId) {
      setActiveWorkspace(workspace.id);
    }
  }, [workspace, activeWorkspaceId, setActiveWorkspace]);
  return {
    activeWorkspaceId: workspace?.id ?? null,
    workspace,
    workspaces,
    switchWorkspace: setActiveWorkspace,
    isLoading: workspacesQuery.isLoading,
    error: workspacesQuery.error,
    refetch: workspacesQuery.refetch,
  };
}

export function useMembers(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.members(workspaceId ?? "none"),
    queryFn: () => api.members(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
  });
}

export function useInvitations(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.invitations(workspaceId ?? "none"),
    queryFn: () => api.invitations(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
  });
}

export function useInviteMember(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: InviteRequest) => api.invite(workspaceId ?? "", payload),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.invitations(workspaceId) });
      }
    },
  });
}

export function useUpdateMemberRole(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { membershipId: string; role: WorkspaceRole }) =>
      api.updateMemberRole(workspaceId ?? "", input.membershipId, input.role),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.members(workspaceId) });
      }
    },
  });
}

export function useUpdateBranding(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: BrandingUpdate) => api.updateBranding(workspaceId ?? "", payload),
    onSuccess: (workspace) => {
      queryClient.setQueryData(queryKeys.workspaces(), (current) =>
        Array.isArray(current)
          ? current.map((item) => (item.id === workspace.id ? workspace : item))
          : current,
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.workspaces() });
    },
  });
}
