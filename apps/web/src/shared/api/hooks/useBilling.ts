"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../endpoints";
import { queryKeys } from "../keys";
import type { CheckoutRequest } from "../types";

export function usePlans() {
  return useQuery({ queryKey: queryKeys.plans(), queryFn: api.plans, staleTime: 5 * 60_000 });
}

export function useSubscription(workspaceId: string | null) {
  return useQuery({
    queryKey: queryKeys.subscription(workspaceId ?? "none"),
    queryFn: api.subscription,
    enabled: Boolean(workspaceId),
  });
}

export function usePayments(workspaceId: string | null, enabled = true) {
  return useQuery({
    queryKey: queryKeys.payments(workspaceId ?? "none"),
    queryFn: api.payments,
    enabled: Boolean(workspaceId) && enabled,
    retry: false,
  });
}

export function useCheckout(workspaceId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CheckoutRequest) => api.checkout(payload),
    onSuccess: (payment) => {
      if (!workspaceId) {
        return;
      }
      if (payment.status === "succeeded") {
        void queryClient.invalidateQueries({ queryKey: queryKeys.subscription(workspaceId) });
      }
      void queryClient.invalidateQueries({ queryKey: queryKeys.payments(workspaceId) });
    },
  });
}
