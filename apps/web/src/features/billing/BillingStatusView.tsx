"use client";

import { CheckCircle2, XCircle } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { queryKeys } from "@/shared/api/keys";
import { ru } from "@/shared/config/ru";
import { Button } from "@/shared/ui/button";

export function BillingStatusView({ status }: { status: "success" | "failed" }) {
  const { activeWorkspaceId } = useActiveWorkspace();
  const queryClient = useQueryClient();
  const text = status === "success" ? ru.pages.billing.success : ru.pages.billing.failed;

  useEffect(() => {
    if (activeWorkspaceId) {
      void queryClient.invalidateQueries({
        queryKey: queryKeys.subscription(activeWorkspaceId),
      });
      void queryClient.invalidateQueries({ queryKey: queryKeys.payments(activeWorkspaceId) });
    }
  }, [activeWorkspaceId, queryClient]);

  return (
    <div className="surface-card max-w-lg p-6">
      {status === "success" ? (
        <CheckCircle2 className="text-success size-8" />
      ) : (
        <XCircle className="text-danger size-8" />
      )}
      <h1 className="mt-3 text-lg font-semibold">{text.title}</h1>
      <p className="text-muted mt-2 text-sm leading-relaxed">{text.description}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button asChild>
          <Link href="/pricing">{ru.pages.pricing.title}</Link>
        </Button>
        <Button asChild variant="secondary">
          <Link href="/">{ru.openStudio}</Link>
        </Button>
      </div>
    </div>
  );
}
