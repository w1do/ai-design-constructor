import type { Subscription } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { Progress } from "@/shared/ui/progress";

export function UsageLimits({ subscription }: { subscription: Subscription | undefined }) {
  if (!subscription) {
    return null;
  }
  const p = ru.pages.pricing;
  const rows = [
    {
      label: p.usageProjects,
      used: subscription.usage.projects,
      limit: subscription.limits.projects,
    },
    {
      label: p.usageGenerations,
      used: subscription.usage.generations,
      limit: subscription.limits.generations_per_month,
    },
    { label: p.usageMembers, used: subscription.usage.members, limit: subscription.limits.members },
    { label: p.usagePresets, used: subscription.usage.presets, limit: subscription.limits.presets },
  ];
  return (
    <section aria-labelledby="usage-title" className="surface-card p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="usage-title" className="text-sm font-semibold">
          {p.usageTitle}
        </h2>
        <span className="text-muted text-xs">
          {p.currentPlanNote}: {subscription.plan_name}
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
