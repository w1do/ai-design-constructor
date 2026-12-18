"use client";

import { useState } from "react";
import { usePayments, usePlans, useSubscription } from "@/shared/api/hooks/useBilling";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import type { Plan } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { formatDateTime, formatPrice } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";
import { CheckoutDialog } from "./CheckoutDialog";
import { PlanCard } from "./PlanCard";
import { PlanComparisonTable } from "./PlanComparisonTable";
import { UsageLimits } from "./UsageLimits";

export function PricingView() {
  const { activeWorkspaceId, workspace } = useActiveWorkspace();
  const plansQuery = usePlans();
  const subscriptionQuery = useSubscription(activeWorkspaceId);
  const paymentsQuery = usePayments(activeWorkspaceId, workspace?.role === "admin");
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
              currentPlan={subscription?.plan ?? null}
              rank={rank}
              currentRank={currentIndex}
              onChoose={setCheckoutPlan}
            />
          ))}
        </div>
      ) : null}
      <UsageLimits subscription={subscription} />
      {plans.length > 0 ? <PlanComparisonTable plans={plans} /> : null}
      {paymentsQuery.data && paymentsQuery.data.length > 0 ? (
        <section aria-labelledby="payments-title" className="surface-card p-4 sm:p-5">
          <h2 id="payments-title" className="text-sm font-semibold">
            {p.paymentsTitle}
          </h2>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="text-muted">
                  <th scope="col" className="py-2 pr-3 font-medium">
                    {p.paymentPlan}
                  </th>
                  <th scope="col" className="py-2 pr-3 font-medium">
                    {p.paymentStatus}
                  </th>
                  <th scope="col" className="py-2 pr-3 font-medium">
                    {p.paymentAmount}
                  </th>
                  <th scope="col" className="py-2 font-medium">
                    {p.paymentDate}
                  </th>
                </tr>
              </thead>
              <tbody>
                {paymentsQuery.data.map((payment) => (
                  <tr key={payment.id} className="border-border border-t">
                    <td className="py-2 pr-3">{payment.plan_code}</td>
                    <td className="py-2 pr-3">
                      <Badge
                        variant={
                          payment.status === "succeeded"
                            ? "success"
                            : payment.status === "failed"
                              ? "danger"
                              : "warning"
                        }
                      >
                        {p.paymentStatuses[payment.status as keyof typeof p.paymentStatuses] ??
                          payment.status}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3">
                      {formatPrice(payment.amount_minor, payment.currency)}
                    </td>
                    <td className="text-muted py-2">{formatDateTime(payment.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
      <CheckoutDialog
        plan={checkoutPlan}
        workspaceId={activeWorkspaceId}
        onOpenChange={(next) => {
          if (!next) {
            setCheckoutPlan(null);
          }
        }}
      />
    </div>
  );
}
