"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useWorkspaceStore } from "@/shared/store/workspaceStore";
import { api } from "../endpoints";
import { queryKeys } from "../keys";
import type { BrandingUpdate, InvitationCreateRequest, WorkspaceRole } from "../types";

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
    queryFn: api.members,
    enabled: Boolean(workspaceId),
  });
}

export function useInvitations(workspaceId: string | null, enabled = true) {
  return useQuery({
    queryKey: queryKeys.invitations(workspaceId ?? "none"),
    queryFn: api.invitations,
    enabled: Boolean(workspaceId) && enabled,
    retry: false,
  });
}

export function useInviteMember(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: InvitationCreateRequest) => api.invite(payload),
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
    mutationFn: (input: { userId: string; role: WorkspaceRole }) =>
      api.updateMemberRole(input.userId, input.role),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.members(workspaceId) });
      }
    },
  });
}

export function useRemoveMember(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => api.removeMember(userId),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.members(workspaceId) });
        void queryClient.invalidateQueries({ queryKey: queryKeys.subscription(workspaceId) });
      }
    },
  });
}

export function useBranding(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.branding(workspaceId ?? "none"),
    queryFn: api.branding,
    enabled: Boolean(workspaceId),
  });
}

export function useBrandingLogo(workspaceId: string | null, hasLogo: boolean) {
  return useQuery({
    queryKey: queryKeys.brandingLogo(workspaceId ?? "none"),
    queryFn: api.brandingLogo,
    enabled: Boolean(workspaceId) && hasLogo,
    retry: false,
    staleTime: 60_000,
  });
}

export function useUpdateBranding(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: BrandingUpdate) => api.updateBranding(payload),
    onSuccess: (branding) => {
      if (workspaceId) {
        queryClient.setQueryData(queryKeys.branding(workspaceId), branding);
      }
    },
  });
}

export function useUploadLogo(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => api.uploadLogo(file),
    onSuccess: (branding) => {
      if (workspaceId) {
        queryClient.setQueryData(queryKeys.branding(workspaceId), branding);
        void queryClient.invalidateQueries({ queryKey: queryKeys.brandingLogo(workspaceId) });
      }
    },
  });
}
