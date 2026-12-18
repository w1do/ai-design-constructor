"use client";

import {
  ArrowRight,
  Check,
  Circle,
  CircleAlert,
  CircleCheck,
  CircleX,
  LoaderCircle,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { useGenerationRun, useLatestRun, useStartGeneration } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import type { GenerationStage, GenerationStageId, GenerationStageStatus } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";
import { toast } from "@/shared/ui/toast";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { useStudioStore } from "@/features/studio/useStudioStore";

const g = ru.studio.generation;

const stageLabels: Record<GenerationStageId, string> = {
  analyze: g.stageAnalyze,
  "design-system": g.stageDesignSystem,
  components: g.stageComponents,
};

const idleStages: GenerationStage[] = [
  { id: "analyze", status: "pending" },
  { id: "design-system", status: "pending" },
  { id: "components", status: "pending" },
];

function StageIcon({ status }: { status: GenerationStageStatus }) {
  if (status === "done") {
    return (
      <span className="bg-primary text-primary-foreground grid size-5 shrink-0 place-items-center rounded-full">
        <Check className="size-3" />
      </span>
    );
  }
  if (status === "active") {
    return (
      <LoaderCircle className="size-5 shrink-0 animate-spin text-[color:var(--accent-text)] motion-reduce:animate-none" />
    );
  }
  if (status === "error") {
    return <CircleX className="text-danger size-5 shrink-0" />;
  }
  return <Circle className="text-muted/50 size-5 shrink-0" />;
}

export function GenerationProgress() {
  const { activeWorkspaceId } = useActiveWorkspace();
  const activeRunId = useStudioStore((state) => state.activeRunId);
  const currentProjectId = useStudioStore((state) => state.currentProjectId);
  const lastSubmittedPrompt = useStudioStore((state) => state.lastSubmittedPrompt);
  const selectedPresetId = useStudioStore((state) => state.selectedPresetId);
  const referenceCount = useStudioStore((state) => state.referenceCount);
  const setActiveRunId = useStudioStore((state) => state.setActiveRunId);
  const replaceSpec = useSpecStore((state) => state.replaceSpec);
  const latestQuery = useLatestRun(activeWorkspaceId, !activeRunId);
  const runQuery = useGenerationRun(activeWorkspaceId, activeRunId);
  const startGeneration = useStartGeneration(activeWorkspaceId);
  const appliedRunRef = useRef<string | null>(null);
  const isLoading = activeRunId ? runQuery.isLoading : latestQuery.isLoading;
  const run = activeRunId ? runQuery.data : latestQuery.data;
  const status = run?.status ?? "idle";
  const stages = run?.stages ?? idleStages;

  useEffect(() => {
    if (!activeRunId || !run || appliedRunRef.current === run.id) {
      return;
    }
    if ((run.status === "succeeded" || run.status === "partial") && run.resultSpec) {
      appliedRunRef.current = run.id;
      replaceSpec(run.resultSpec);
      toast({
        title: g.readyToast,
        description: g.readyText,
        variant: "success",
        durationMs: 4000,
      });
    }
  }, [activeRunId, run, replaceSpec]);

  const title =
    status === "succeeded"
      ? g.doneTitle
      : status === "error"
        ? g.errorTitle
        : status === "partial"
          ? g.partialTitle
          : g.title;

  const canRetry = Boolean(currentProjectId && lastSubmittedPrompt);
  const retry = () => {
    if (!currentProjectId || !lastSubmittedPrompt) {
      return;
    }
    startGeneration.mutate(
      {
        projectId: currentProjectId,
        payload: { prompt: lastSubmittedPrompt, presetId: selectedPresetId, referenceCount },
      },
      {
        onSuccess: (nextRun) => setActiveRunId(nextRun.id),
        onError: () => toast({ title: g.errorToast, variant: "error" }),
      },
    );
  };

  return (
    <section
      aria-label={g.statusLabel}
      className="promo-card border-border relative overflow-hidden rounded-2xl border p-4"
    >
      <div
        aria-hidden="true"
        className="bg-primary/25 pointer-events-none absolute -right-10 -bottom-16 size-44 rounded-full blur-3xl"
      />
      <div className="relative flex items-center gap-2.5">
        <span className="border-primary/30 bg-primary/10 grid size-9 shrink-0 place-items-center rounded-full border">
          {status === "succeeded" ? (
            <CircleCheck className="text-success size-5" />
          ) : status === "error" ? (
            <CircleAlert className="text-danger size-5" />
          ) : status === "running" || status === "queued" ? (
            <LoaderCircle className="size-5 animate-spin text-[color:var(--accent-text)] motion-reduce:animate-none" />
          ) : (
            <Sparkles className="size-5 text-[color:var(--accent-text)]" />
          )}
        </span>
        <h2 className="text-sm font-semibold">{title}</h2>
        <p className="sr-only" aria-live="polite">
          {title}
        </p>
      </div>
      {isLoading ? (
        <div className="relative mt-3.5 space-y-2.5">
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-4 w-3/5" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      ) : (
        <>
          <ol role="list" aria-label={g.statusLabel} className="relative mt-3.5 space-y-2.5">
            {stages.map((stage) => (
              <li
                key={stage.id}
                aria-current={stage.status === "active" ? "step" : undefined}
                className="flex items-center gap-2.5 text-xs"
              >
                <StageIcon status={stage.status} />
                <span
                  className={cn(
                    "truncate",
                    stage.status === "pending" ? "text-muted" : "text-foreground",
                    stage.status === "error" && "text-danger",
                  )}
                >
                  {stageLabels[stage.id]}
                  {stage.status === "active" ? "..." : ""}
                </span>
                <span className="sr-only">
                  {stage.status === "done"
                    ? g.stageDone
                    : stage.status === "active"
                      ? g.stageActive
                      : stage.status === "error"
                        ? g.stageError
                        : g.stagePending}
                </span>
              </li>
            ))}
          </ol>
          {status === "error" ? (
            <div
              role="alert"
              className="border-danger/40 bg-danger/10 text-danger relative mt-3 rounded-xl border p-2.5 text-xs"
            >
              <p className="leading-relaxed">{run?.error ?? g.errorText}</p>
              {canRetry ? (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  className="mt-2"
                  disabled={startGeneration.isPending}
                  onClick={retry}
                >
                  {g.retry}
                </Button>
              ) : null}
            </div>
          ) : null}
          {status === "partial" ? (
            <div
              role="status"
              className="border-warning/40 bg-warning/10 text-muted relative mt-3 rounded-xl border p-2.5 text-xs"
            >
              <p className="leading-relaxed">{g.partialText}</p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {canRetry ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={startGeneration.isPending}
                    onClick={retry}
                  >
                    {g.continue}
                  </Button>
                ) : null}
                {run ? (
                  <Button asChild size="sm" variant="ghost">
                    <Link href={`/projects/${run.projectId}`}>
                      {g.openProject}
                      <ArrowRight className="size-3.5" />
                    </Link>
                  </Button>
                ) : null}
              </div>
            </div>
          ) : null}
          {status === "succeeded" && run ? (
            <div className="relative mt-3">
              <Button asChild variant="secondary" size="sm">
                <Link href={`/projects/${run.projectId}`}>
                  {g.openProject}
                  <ArrowRight className="size-3.5" />
                </Link>
              </Button>
            </div>
          ) : null}
          {status === "idle" ? (
            <p className="text-muted relative mt-3 text-xs leading-relaxed">{g.idleHint}</p>
          ) : null}
        </>
      )}
    </section>
  );
}
