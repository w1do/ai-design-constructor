"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type PresetQuery, type StartGenerationInput } from "../endpoints";
import { queryKeys } from "../keys";
import type { GenerationRun, ProjectCreateRequest, SpecPatchRequest } from "../types";

export function usePresets(params: PresetQuery = {}) {
  return useQuery({
    queryKey: queryKeys.presets(params),
    queryFn: () => api.presets(params),
    staleTime: 5 * 60_000,
  });
}

export function usePresetDetail(presetId: string | null) {
  return useQuery({
    queryKey: queryKeys.preset(presetId ?? "none"),
    queryFn: () => api.preset(presetId ?? ""),
    enabled: Boolean(presetId),
    staleTime: 5 * 60_000,
    retry: false,
  });
}

export function useProjects(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.projects(workspaceId ?? "none"),
    queryFn: api.projects,
    enabled: Boolean(workspaceId),
  });
}

export function useProject(workspaceId: string | null, projectId: string) {
  return useQuery({
    queryKey: queryKeys.project(workspaceId ?? "none", projectId),
    queryFn: () => api.project(projectId),
    enabled: Boolean(workspaceId) && Boolean(projectId),
    retry: false,
  });
}

export function useProjectSpec(workspaceId: string | null, projectId: string) {
  return useQuery({
    queryKey: queryKeys.projectSpec(workspaceId ?? "none", projectId),
    queryFn: () => api.projectSpec(projectId),
    enabled: Boolean(workspaceId) && Boolean(projectId),
    retry: false,
  });
}

export function useReferences(workspaceId: string | null, projectId: string) {
  return useQuery({
    queryKey: queryKeys.references(workspaceId ?? "none", projectId),
    queryFn: () => api.references(projectId),
    enabled: Boolean(workspaceId) && Boolean(projectId),
  });
}

export function useCreateProject(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ProjectCreateRequest) => api.createProject(payload),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.projects(workspaceId) });
        void queryClient.invalidateQueries({ queryKey: queryKeys.subscription(workspaceId) });
      }
    },
  });
}

export function usePatchSpec(workspaceId: string | null, projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: SpecPatchRequest) => api.patchSpec(projectId, payload),
    onSuccess: (spec) => {
      if (workspaceId) {
        queryClient.setQueryData(queryKeys.projectSpec(workspaceId, projectId), spec);
      }
    },
    onError: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({
          queryKey: queryKeys.projectSpec(workspaceId, projectId),
        });
      }
    },
  });
}

export function useUploadReferences(workspaceId: string | null, projectId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (files: File[]) => api.uploadReferences(projectId, files),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({
          queryKey: queryKeys.references(workspaceId, projectId),
        });
      }
    },
  });
}

export function useStartGeneration(workspaceId: string | null, projectId?: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { projectId: string; payload: StartGenerationInput }) =>
      api.startGeneration(input.projectId, input.payload),
    onSuccess: (run) => {
      if (!workspaceId) {
        return;
      }
      void queryClient.invalidateQueries({ queryKey: queryKeys.projects(workspaceId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.subscription(workspaceId) });
      const targetProject = projectId ?? run.project_id;
      queryClient.setQueryData(queryKeys.run(workspaceId, targetProject, run.id), run);
    },
  });
}

export function runRefetchInterval(query: {
  state: { data?: GenerationRun | null };
}): number | false {
  const status = query.state.data?.status;
  if (status === "succeeded" || status === "partial" || status === "failed") {
    return false;
  }
  return 900;
}

export function useGenerationRun(
  workspaceId: string | null,
  projectId: string | null,
  runId: string | null,
) {
  return useQuery({
    queryKey: queryKeys.run(workspaceId ?? "none", projectId ?? "none", runId ?? "none"),
    queryFn: () => api.generation(projectId ?? "", runId ?? ""),
    enabled: Boolean(workspaceId) && Boolean(projectId) && Boolean(runId),
    refetchInterval: runRefetchInterval,
  });
}

export function useGenerationHistory(workspaceId: string | null, projectId: string | null) {
  return useQuery({
    queryKey: queryKeys.generations(workspaceId ?? "none", projectId ?? "none"),
    queryFn: () => api.generations(projectId ?? ""),
    enabled: Boolean(workspaceId) && Boolean(projectId),
    retry: false,
  });
}

export function useRetryGeneration(workspaceId: string | null, projectId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (runId: string) => api.retryGeneration(projectId ?? "", runId),
    onSuccess: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.projects(workspaceId) });
        void queryClient.invalidateQueries({ queryKey: queryKeys.subscription(workspaceId) });
      }
    },
  });
}

export function useApplyPreset(workspaceId: string | null, projectId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (presetId: string) => api.applyPreset(projectId ?? "", presetId),
    onSuccess: (spec) => {
      if (workspaceId && projectId) {
        const record = {
          id: spec.id,
          workspace_id: workspaceId,
          project_id: spec.project_id,
          version: spec.version,
          content: spec.content,
          openspec: spec.openspec,
          created_at: spec.created_at,
          updated_at: spec.updated_at,
        };
        queryClient.setQueryData(queryKeys.projectSpec(workspaceId, projectId), record);
      }
    },
  });
}

export function useBuildExport(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (projectId: string) => api.buildExport(projectId),
    onSuccess: (_job, projectId) => {
      if (workspaceId) {
        void queryClient.invalidateQueries({
          queryKey: queryKeys.projectSpec(workspaceId, projectId),
        });
      }
    },
  });
}
