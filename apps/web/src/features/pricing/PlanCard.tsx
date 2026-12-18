import { Check, Minus } from "lucide-react";
import type { BillingPeriod, Plan, PlanCode } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { formatPrice } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";

interface PlanCardProps {
  plan: Plan;
  period: BillingPeriod;
  currentPlan: PlanCode | null;
  rank: number;
  currentRank: number;
  onChoose: (plan: Plan) => void;
}

export function PlanCard({
  plan,
  period,
  currentPlan,
  rank,
  currentRank,
  onChoose,
}: PlanCardProps) {
  const p = ru.pages.pricing;
  const price = period === "month" ? plan.monthlyPriceMinor : plan.yearlyPriceMinor;
  const isCurrent = currentPlan === plan.code;
  const label = isCurrent ? p.current : rank > currentRank ? `${p.upgrade} ${plan.name}` : p.choose;
  return (
    <article
      className={cn(
        "relative flex flex-col gap-3 rounded-2xl border p-5",
        plan.popular
          ? "border-primary bg-[linear-gradient(180deg,color-mix(in_srgb,var(--primary)_10%,var(--card)),var(--card))] shadow-[var(--card-glow)_0_18px_60px_-20px]"
          : "border-border bg-card",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{plan.name}</h2>
        {plan.popular ? <Badge variant="primary">{p.popular}</Badge> : null}
        {isCurrent ? <Badge variant="success">{p.current}</Badge> : null}
      </div>
      <p className="text-muted min-h-10 text-sm leading-relaxed">{plan.description}</p>
      <div>
        <span className="text-3xl font-semibold tracking-tight">
          {formatPrice(price, plan.currency)}
        </span>{" "}
        <span className="text-muted text-xs">{period === "month" ? p.perMonth : p.perYear}</span>
        {period === "year" && price > 0 ? (
          <p className="text-muted mt-1 text-[11px]">{p.billedYearly}</p>
        ) : null}
      </div>
      <div>
        <p className="text-muted text-[11px] font-medium tracking-wide uppercase">{p.planLimits}</p>
        <ul className="mt-2 space-y-2 text-sm">
          <li className="flex items-start gap-2">
            <Check className="text-success mt-0.5 size-4 shrink-0" />
            {p.usageProjects}: {plan.limits.projects}
          </li>
          <li className="flex items-start gap-2">
            <Check className="text-success mt-0.5 size-4 shrink-0" />
            {p.usageGenerations}: {plan.limits.generationsPerMonth}
          </li>
          <li className="flex items-start gap-2">
            <Check className="text-success mt-0.5 size-4 shrink-0" />
            {p.usageMembers}: {plan.limits.members}
          </li>
          <li className="flex items-start gap-2">
            <Check className="text-success mt-0.5 size-4 shrink-0" />
            {p.usagePresets}: {plan.limits.presets}
          </li>
        </ul>
        <ul className="border-border text-muted mt-3 space-y-2 border-t pt-3 text-xs">
          <li className="flex items-start gap-2">
            {plan.whiteLabel ? (
              <Check className="text-success mt-0.5 size-4 shrink-0" />
            ) : (
              <Minus className="mt-0.5 size-4 shrink-0" />
            )}
            {p.compareWhiteLabel}
          </li>
          <li className="flex items-start gap-2">
            {plan.prioritySupport ? (
              <Check className="text-success mt-0.5 size-4 shrink-0" />
            ) : (
              <Minus className="mt-0.5 size-4 shrink-0" />
            )}
            {p.comparePriority}
          </li>
        </ul>
      </div>
      <Button
        type="button"
        variant={plan.popular ? "primary" : "secondary"}
        className="mt-auto w-full"
        disabled={isCurrent}
        onClick={() => onChoose(plan)}
      >
        {label}
      </Button>
    </article>
  );
}
