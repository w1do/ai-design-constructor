import type { Plan } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";

export function PlanComparisonTable({ plans }: { plans: Plan[] }) {
  const p = ru.pages.pricing;
  const rows: Array<{ label: string; value: (plan: Plan) => string }> = [
    { label: p.compareProjects, value: (plan) => String(plan.limits.projects) },
    { label: p.compareGenerations, value: (plan) => String(plan.limits.generationsPerMonth) },
    { label: p.compareMembers, value: (plan) => String(plan.limits.members) },
    { label: p.comparePresets, value: (plan) => String(plan.limits.presets) },
    { label: p.compareWhiteLabel, value: (plan) => (plan.whiteLabel ? p.yes : p.no) },
    { label: p.compareExport, value: (plan) => (plan.code === "free" ? p.no : p.yes) },
    { label: p.comparePriority, value: (plan) => (plan.prioritySupport ? p.yes : p.no) },
  ];
  return (
    <section aria-labelledby="comparison-title">
      <h2 id="comparison-title" className="text-fluid-title font-semibold">
        {p.comparisonTitle}
      </h2>
      <div className="border-border bg-card mt-3 rounded-2xl border">
        <table className="w-full table-fixed border-collapse text-left text-[11px] sm:text-sm">
          <caption className="sr-only">{p.comparisonTitle}</caption>
          <thead>
            <tr>
              <th
                scope="col"
                className="border-border bg-card text-muted sticky top-[72px] z-10 w-[34%] rounded-tl-2xl border-b px-2.5 py-3 font-medium sm:px-4"
              >
                {p.compareFeature}
              </th>
              {plans.map((plan) => (
                <th
                  key={plan.code}
                  scope="col"
                  className="border-border bg-card sticky top-[72px] z-10 border-b px-2 py-3 text-center font-semibold sm:px-4"
                >
                  {plan.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label} className="border-border/70 border-b last:border-0">
                <th scope="row" className="px-2.5 py-3 text-left font-normal sm:px-4">
                  {row.label}
                </th>
                {plans.map((plan) => (
                  <td key={plan.code} className="text-muted px-2 py-3 text-center sm:px-4">
                    {row.value(plan)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
