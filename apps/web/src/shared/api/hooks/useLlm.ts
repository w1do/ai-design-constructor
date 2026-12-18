"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../endpoints";
import { queryKeys } from "../keys";
import type { LlmSettingsUpdate } from "../types";

export function useLlmSettings(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.llm(workspaceId ?? "none"),
    queryFn: () => api.llmSettings(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
  });
}

export function useUpdateLlmSettings(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: LlmSettingsUpdate) => api.updateLlmSettings(workspaceId ?? "", payload),
    onSuccess: (settings) => {
      if (workspaceId) {
        queryClient.setQueryData(queryKeys.llm(workspaceId), settings);
      }
    },
  });
}

export function useCheckLlm(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.checkLlm(workspaceId ?? ""),
    onSettled: () => {
      if (workspaceId) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.llm(workspaceId) });
      }
    },
  });
}
