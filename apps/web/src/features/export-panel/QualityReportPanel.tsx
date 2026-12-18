"use client";

import type { AssetsReport, ChecklistReport } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";

interface QualityReportPanelProps {
  checklistReport?: ChecklistReport | null;
  assetsReport?: AssetsReport | null;
  className?: string;
}

export function QualityReportPanel({
  checklistReport,
  assetsReport,
  className,
}: QualityReportPanelProps) {
  if (!checklistReport && !assetsReport) {
    return null;
  }
  const q = ru.studio.quality;
  const autofixed = checklistReport?.autofixed ?? [];
  const defects =
    checklistReport?.components.flatMap((item) =>
      item.defects.map((defect) => ({ ...defect, component: defect.component || item.component })),
    ) ?? [];
  const needsManual = checklistReport?.components.filter((item) => item.needs_manual_work) ?? [];
  return (
    <section
      aria-label={q.title}
      className={cn(
        "border-border bg-surface/50 mt-4 space-y-3 rounded-xl border p-3 text-xs",
        className,
      )}
    >
      <div>
        <h3 className="text-sm font-semibold">{q.title}</h3>
        <p className="text-muted mt-1 leading-relaxed">{q.description}</p>
      </div>
      {checklistReport ? (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-muted">{q.scoreLabel}</span>
            <span className="flex items-center gap-2">
              <span className="text-foreground font-semibold">
                {q.percent(checklistReport.score)}
              </span>
              <span
                className={cn(
                  "rounded-full border px-2 py-0.5 text-[11px]",
                  checklistReport.passed
                    ? "border-success/40 text-success"
                    : "border-warning/40 text-warning",
                )}
              >
                {checklistReport.passed ? q.passed : q.failed}
              </span>
            </span>
          </div>
          <p className="text-muted">
            {q.passScore}: {q.percent(checklistReport.pass_score)}
          </p>
          <p className="text-muted">{q.autofixed(autofixed.length)}</p>
          <div>
            <p className="text-foreground font-medium">{q.defectsTitle}</p>
            {defects.length > 0 ? (
              <ul className="text-muted mt-1 list-disc space-y-1 pl-4">
                {defects.map((defect, index) => (
                  <li key={`${defect.component}-${defect.check}-${index}`}>
                    {defect.component} · {defect.check}: {defect.message}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted mt-1">{q.noDefects}</p>
            )}
          </div>
          <div>
            <p className="text-foreground font-medium">{q.needsManualTitle}</p>
            {needsManual.length > 0 ? (
              <ul className="text-muted mt-1 flex flex-wrap gap-1">
                {needsManual.map((item) => (
                  <li
                    key={item.component}
                    className="border-warning/40 bg-warning/10 rounded-md border px-1.5 py-0.5"
                  >
                    {item.component || q.unknownComponent}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted mt-1">{q.needsManualEmpty}</p>
            )}
          </div>
        </div>
      ) : null}
      {assetsReport ? (
        <div className="border-border space-y-2 border-t pt-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-foreground font-medium">{q.assetsTitle}</span>
            <span className="text-muted">
              {q.assetsSummary(assetsReport.requested, assetsReport.resolved)}
            </span>
          </div>
          <p className={assetsReport.mcp_available ? "text-success" : "text-warning"}>
            {assetsReport.mcp_available ? q.mcpAvailable : q.mcpUnavailable}
          </p>
          <div>
            <p className="text-foreground font-medium">{q.degradedTitle}</p>
            {assetsReport.degraded.length > 0 ? (
              <ul className="text-muted mt-1 list-disc space-y-1 pl-4">
                {assetsReport.degraded.map((item, index) => (
                  <li key={`${item.component}-${item.kind}-${index}`}>
                    {q.degradedItem(item.component, item.kind, item.reason, item.fallback)}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted mt-1">{q.degradedEmpty}</p>
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}
