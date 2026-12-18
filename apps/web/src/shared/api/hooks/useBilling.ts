"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../endpoints";
import { queryKeys } from "../keys";
import type { CheckoutRequest } from "../types";

export function usePlans() {
  return useQuery({ queryKey: queryKeys.plans(), queryFn: api.plans });
}

export function useSubscription(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.subscription(workspaceId ?? "none"),
    queryFn: () => api.subscription(workspaceId ?? ""),
    enabled: Boolean(workspaceId),
  });
}

export function useCheckout(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CheckoutRequest) => api.checkout(workspaceId ?? "", payload),
    onSuccess: (result) => {
      if (!workspaceId) {
        return;
      }
      queryClient.setQueryData(queryKeys.subscription(workspaceId), result.subscription);
      void queryClient.invalidateQueries({ queryKey: queryKeys.workspaces() });
    },
  });
}
