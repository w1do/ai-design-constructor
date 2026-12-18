"use client";

import { ArrowRight, CreditCard, Users } from "lucide-react";
import Link from "next/link";
import { useSubscription } from "@/shared/api/hooks/useBilling";
import { useActiveWorkspace, useMembers } from "@/shared/api/hooks/useWorkspaces";
import type { PlanCode } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { BrandingForm } from "@/features/settings-panel/BrandingForm";
import { LlmSettingsForm } from "@/features/settings-panel/LlmSettingsForm";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";

const planLabels: Record<PlanCode, string> = {
  free: ru.pages.pricing.planFree,
  pro: ru.pages.pricing.planPro,
  studio: ru.pages.pricing.planStudio,
};

export function SettingsView() {
  const { activeWorkspaceId } = useActiveWorkspace();
  const membersQuery = useMembers(activeWorkspaceId);
  const subscriptionQuery = useSubscription(activeWorkspaceId);
  const s = ru.workspace.settingsPage;
  const membersCount = membersQuery.data?.length ?? 0;
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-fluid-title font-semibold">{s.title}</h1>
        <p className="text-muted mt-1.5 max-w-2xl text-sm leading-relaxed">{s.description}</p>
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        <Card className="flex flex-col gap-2 p-5">
          <div className="flex items-center gap-2">
            <span className="bg-primary/15 grid size-9 place-items-center rounded-xl text-[color:var(--accent-text)]">
              <Users className="size-[18px]" />
            </span>
            <h2 className="text-sm font-semibold">{s.workspaceCardTitle}</h2>
          </div>
          <p className="text-muted text-sm leading-relaxed">{s.workspaceCardText}</p>
          <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-1">
            <Badge>
              {s.membersLabel}: {membersCount}
            </Badge>
            <Button asChild variant="secondary" size="sm">
              <Link href="/settings/workspace">
                {s.openWorkspace}
                <ArrowRight className="size-3.5" />
              </Link>
            </Button>
          </div>
        </Card>
        <Card className="flex flex-col gap-2 p-5">
          <div className="flex items-center gap-2">
            <span className="bg-primary/15 grid size-9 place-items-center rounded-xl text-[color:var(--accent-text)]">
              <CreditCard className="size-[18px]" />
            </span>
            <h2 className="text-sm font-semibold">{s.planCardTitle}</h2>
          </div>
          <p className="text-muted text-sm leading-relaxed">{s.planCardText}</p>
          <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-1">
            <Badge variant="primary">
              {subscriptionQuery.data
                ? (planLabels[subscriptionQuery.data.plan as PlanCode] ??
                  subscriptionQuery.data.plan_name)
                : "—"}
            </Badge>
            <Button asChild variant="secondary" size="sm">
              <Link href="/pricing">
                {s.openPricing}
                <ArrowRight className="size-3.5" />
              </Link>
            </Button>
          </div>
        </Card>
      </div>
      <Card className="p-5">
        <LlmSettingsForm key={`llm-${activeWorkspaceId ?? "none"}`} />
      </Card>
      <Card className="p-5">
        <BrandingForm key={`branding-${activeWorkspaceId ?? "none"}`} />
      </Card>
    </div>
  );
}
