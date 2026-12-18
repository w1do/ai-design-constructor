"use client";

import { useState } from "react";
import { usePlans, useSubscription } from "@/shared/api/hooks/useBilling";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import type { BillingPeriod, Plan } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";
import { CheckoutDialog } from "./CheckoutDialog";
import { PlanCard } from "./PlanCard";
import { PlanComparisonTable } from "./PlanComparisonTable";
import { UsageLimits } from "./UsageLimits";

export function PricingView() {
  const { activeWorkspaceId } = useActiveWorkspace();
  const plansQuery = usePlans();
  const subscriptionQuery = useSubscription(activeWorkspaceId);
  const [period, setPeriod] = useState<BillingPeriod>("month");
  const [checkoutPlan, setCheckoutPlan] = useState<Plan | null>(null);
  const p = ru.pages.pricing;
  const plans = plansQuery.data ?? [];
  const subscription = subscriptionQuery.data;
  const currentPlan = plans.find((plan) => plan.code === subscription?.plan);
  const currentIndex = currentPlan ? plans.indexOf(currentPlan) : -1;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-fluid-title font-semibold">{p.title}</h1>
          <p className="text-muted mt-1.5 max-w-2xl text-sm leading-relaxed">{p.subtitle}</p>
        </div>
        <div
          role="group"
          aria-label={p.periodLabel}
          className="border-border bg-surface inline-flex rounded-xl border p-1"
        >
          {(["month", "year"] as const).map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={period === value}
              onClick={() => setPeriod(value)}
              className={cn(
                "focus-visible:ring-ring rounded-lg px-3 py-1.5 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none",
                period === value
                  ? "bg-primary/15 text-foreground"
                  : "text-muted hover:text-foreground",
              )}
            >
              {value === "month" ? p.periodMonth : p.periodYear}
              {value === "year" ? (
                <span className="bg-success/15 text-success ml-1.5 rounded-full px-1.5 py-0.5 text-[10px]">
                  {p.saveBadge}
                </span>
              ) : null}
            </button>
          ))}
        </div>
      </div>
      {plansQuery.isLoading ? (
        <div className="grid gap-3 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-[380px] w-full" />
          ))}
        </div>
      ) : null}
      {plansQuery.isError ? (
        <div role="alert" className="surface-card text-danger p-5 text-sm">
          <p>{p.error}</p>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="mt-3"
            onClick={() => void plansQuery.refetch()}
          >
            {p.errorRetry}
          </Button>
        </div>
      ) : null}
      {plans.length > 0 ? (
        <div className="grid items-stretch gap-3 lg:grid-cols-3">
          {plans.map((plan, rank) => (
            <PlanCard
              key={plan.code}
              plan={plan}
              period={period}
              currentPlan={subscription?.plan ?? null}
              rank={rank}
              currentRank={currentIndex}
              onChoose={setCheckoutPlan}
            />
          ))}
        </div>
      ) : null}
      <UsageLimits plan={currentPlan} subscription={subscription} />
      {plans.length > 0 ? <PlanComparisonTable plans={plans} /> : null}
      <CheckoutDialog
        plan={checkoutPlan}
        period={period}
        workspaceId={activeWorkspaceId}
        open={Boolean(checkoutPlan)}
        onOpenChange={(next) => {
          if (!next) {
            setCheckoutPlan(null);
          }
        }}
      />
    </div>
  );
}
