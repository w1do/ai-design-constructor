"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../endpoints";
import { queryKeys } from "../keys";
import type {
  CreateProjectRequest,
  ExportRequest,
  GenerationRun,
  StartGenerationRequest,
} from "../types";

export function usePresets() {
  return useQuery({ queryKey: queryKeys.presets(), queryFn: api.presets, staleTime: 5 * 60_000 });
}

export function useProjects(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.projects(workspaceId ?? "none"),
    queryFn: () => api.projects(),
    enabled: Boolean(workspaceId),
  });
}

export function useProject(workspaceId: string | null, projectId: string) {
  return useQuery({
    queryKey: queryKeys.project(workspaceId ?? "none", projectId),
    queryFn: () => api.project(projectId),
    enabled: Boolean(workspaceId) && Boolean(projectId),
  });
}

export function useCreateProject(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateProjectRequest) => api.createProject(payload),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.projects(workspaceId) });
        void queryClient.invalidateQueries({ queryKey: queryKeys.subscription(workspaceId) });
      }
    },
  });
}

export function useStartGeneration(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { projectId: string; payload: StartGenerationRequest }) =>
      api.startGeneration(input.projectId, input.payload),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.latestRun(workspaceId) });
        void queryClient.invalidateQueries({ queryKey: queryKeys.projects(workspaceId) });
        void queryClient.invalidateQueries({ queryKey: queryKeys.subscription(workspaceId) });
      }
    },
  });
}

function runRefetchInterval(query: { state: { data?: GenerationRun | null } }): number | false {
  const status = query.state.data?.status;
  if (status === "succeeded" || status === "partial" || status === "error") {
    return false;
  }
  return 900;
}

export function useLatestRun(workspaceId: string | null, enabled = true) {
  return useQuery({
    queryKey: queryKeys.latestRun(workspaceId ?? "none"),
    queryFn: () => api.latestRun(),
    enabled: Boolean(workspaceId) && enabled,
    refetchInterval: runRefetchInterval,
  });
}

export function useGenerationRun(workspaceId: string | null, runId: string | null) {
  return useQuery({
    queryKey: queryKeys.run(runId ?? "none"),
    queryFn: () => api.run(runId ?? ""),
    enabled: Boolean(workspaceId) && Boolean(runId),
    refetchInterval: runRefetchInterval,
  });
}

export function useExportProject() {
  return useMutation({
    mutationFn: (input: { projectId: string; payload: ExportRequest }) =>
      api.exportProject(input.projectId, input.payload),
  });
}
