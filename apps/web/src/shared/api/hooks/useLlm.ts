"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../endpoints";
import { queryKeys } from "../keys";

export function useLlmStatus() {
  return useQuery({
    queryKey: queryKeys.llmStatus(),
    queryFn: api.checkLlm,
    retry: false,
    staleTime: 60_000,
  });
}

export function useCheckLlm() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.checkLlm(),
    onSuccess: (result) => {
      queryClient.setQueryData(queryKeys.llmStatus(), result);
    },
    onError: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.llmStatus() });
    },
  });
}
