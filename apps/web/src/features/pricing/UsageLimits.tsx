import type { Plan, Subscription } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { formatPrice } from "@/shared/lib/format";
import { Progress } from "@/shared/ui/progress";

interface UsageLimitsProps {
  plan: Plan | undefined;
  subscription: Subscription | undefined;
}

export function UsageLimits({ plan, subscription }: UsageLimitsProps) {
  if (!plan || !subscription) {
    return null;
  }
  const p = ru.pages.pricing;
  const rows = [
    { label: p.usageProjects, used: subscription.usage.projects, limit: plan.limits.projects },
    {
      label: p.usageGenerations,
      used: subscription.usage.generations,
      limit: plan.limits.generationsPerMonth,
    },
    { label: p.usageMembers, used: subscription.usage.members, limit: plan.limits.members },
    { label: p.usagePresets, used: subscription.usage.presets, limit: plan.limits.presets },
  ];
  const price = subscription.period === "month" ? plan.monthlyPriceMinor : plan.yearlyPriceMinor;
  return (
    <section aria-labelledby="usage-title" className="surface-card p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="usage-title" className="text-sm font-semibold">
          {p.usageTitle}
        </h2>
        <span className="text-muted text-xs">
          {p.currentPlanNote}: {plan.name} · {formatPrice(price, plan.currency)}{" "}
          {subscription.period === "month" ? p.perMonth : p.perYear}
        </span>
      </div>
      <div className="mt-3 grid gap-4 sm:grid-cols-2">
        {rows.map((row) => (
          <div key={row.label}>
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="text-muted">{row.label}</span>
              <span className="font-medium">{p.usageOf(row.used, row.limit)}</span>
            </div>
            <Progress
              value={row.used}
              max={row.limit}
              label={`${row.label}: ${p.usageOf(row.used, row.limit)}`}
              className="mt-2"
            />
          </div>
        ))}
      </div>
    </section>
  );
}
