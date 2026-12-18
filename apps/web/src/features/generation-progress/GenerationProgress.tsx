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
import { api } from "@/shared/api/endpoints";
import {
  useGenerationHistory,
  useGenerationRun,
  useProjects,
  useRetryGeneration,
} from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { parseDesignSystemSpec } from "@/shared/spec/schema";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";
import { toast } from "@/shared/ui/toast";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { useStudioStore } from "@/features/studio/useStudioStore";

const g = ru.studio.generation;

const stageOrder = [
  { backend: "analyze_request", label: g.stageAnalyze },
  { backend: "build_design_system", label: g.stageDesignSystem },
  { backend: "fetch_assets", label: g.stageAssets },
  { backend: "checklist", label: g.stageChecklist },
  { backend: "generate_components", label: g.stageComponents },
] as const;

type StageStatus = "pending" | "active" | "done" | "error";

interface StageView {
  id: string;
  label: string;
  status: StageStatus;
}

function stageViews(status: string, stage: string | null): StageView[] {
  const index = stageOrder.findIndex((item) => item.backend === stage);
  return stageOrder.map((item, itemIndex) => {
    if (status === "succeeded") {
      return { id: item.backend, label: item.label, status: "done" };
    }
    if (status === "partial") {
      return { id: item.backend, label: item.label, status: "done" };
    }
    if (status === "failed") {
      const errorIndex = index >= 0 ? index : 0;
      const value: StageStatus =
        itemIndex < errorIndex ? "done" : itemIndex === errorIndex ? "error" : "pending";
      return { id: item.backend, label: item.label, status: value };
    }
    if (status === "queued") {
      return { id: item.backend, label: item.label, status: "pending" };
    }
    const activeIndex = index >= 0 ? index : 0;
    const value: StageStatus =
      itemIndex < activeIndex ? "done" : itemIndex === activeIndex ? "active" : "pending";
    return { id: item.backend, label: item.label, status: value };
  });
}

function StageIcon({ status }: { status: StageStatus }) {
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
  const setCurrentProjectId = useStudioStore((state) => state.setCurrentProjectId);
  const setActiveRunId = useStudioStore((state) => state.setActiveRunId);
  const loadServerSpec = useSpecStore((state) => state.loadServerSpec);
  const projectsQuery = useProjects(activeWorkspaceId);
  const fallbackProjectId = projectsQuery.data?.[0]?.id ?? null;
  const historyQuery = useGenerationHistory(activeWorkspaceId, fallbackProjectId);
  const fallbackRun = historyQuery.data?.[0] ?? null;
  const effectiveProjectId = currentProjectId ?? fallbackProjectId;
  const effectiveRunId = activeRunId ?? fallbackRun?.id ?? null;
  const runQuery = useGenerationRun(activeWorkspaceId, effectiveProjectId, effectiveRunId);
  const retryGeneration = useRetryGeneration(activeWorkspaceId, effectiveProjectId);
  const appliedRunRef = useRef<string | null>(null);
  const isLoading = runQuery.isLoading && Boolean(effectiveRunId);
  const run = effectiveRunId ? runQuery.data : null;
  const status = run?.status ?? "idle";
  const stages = stageViews(status, run?.stage ?? null);
  const isActive = status === "queued" || status === "running";

  useEffect(() => {
    if (!activeRunId || !run || run.id !== activeRunId) {
      return;
    }
    if (run.status !== "succeeded" || !effectiveProjectId) {
      return;
    }
    if (appliedRunRef.current === run.id) {
      return;
    }
    appliedRunRef.current = run.id;
    let cancelled = false;
    void api
      .projectSpec(effectiveProjectId)
      .then((record) => {
        if (cancelled) {
          return;
        }
        const parsed = parseDesignSystemSpec(record.content);
        if (parsed) {
          loadServerSpec(parsed, record.version);
        }
        toast({
          title: g.readyToast,
          description: g.readyText,
          variant: "success",
          durationMs: 4000,
        });
      })
      .catch(() => {
        if (!cancelled) {
          toast({ title: g.errorToast, variant: "error" });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [activeRunId, run, effectiveProjectId, loadServerSpec]);

  const title =
    status === "succeeded"
      ? g.doneTitle
      : status === "failed"
        ? g.errorTitle
        : status === "partial"
          ? g.partialTitle
          : g.title;

  const canRetry = Boolean(effectiveProjectId && effectiveRunId);
  const retry = () => {
    if (!effectiveProjectId || !effectiveRunId) {
      return;
    }
    retryGeneration.mutate(effectiveRunId, {
      onSuccess: (nextRun) => {
        if (currentProjectId === null) {
          setCurrentProjectId(effectiveProjectId);
        }
        setActiveRunId(nextRun.id);
      },
      onError: () => toast({ title: g.errorToast, variant: "error" }),
    });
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
          ) : status === "failed" ? (
            <CircleAlert className="text-danger size-5" />
          ) : isActive ? (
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
                  {stage.label}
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
          {status === "failed" ? (
            <div
              role="alert"
              className="border-danger/40 bg-danger/10 text-danger relative mt-3 rounded-xl border p-2.5 text-xs"
            >
              <p className="leading-relaxed">{run?.error_message ?? g.errorText}</p>
              {canRetry ? (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  className="mt-2"
                  disabled={retryGeneration.isPending}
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
              <p className="leading-relaxed">{run?.error_message ?? g.partialText}</p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {canRetry ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={retryGeneration.isPending}
                    onClick={retry}
                  >
                    {g.continue}
                  </Button>
                ) : null}
                {effectiveProjectId ? (
                  <Button asChild size="sm" variant="ghost">
                    <Link href={`/projects/${effectiveProjectId}`}>
                      {g.openProject}
                      <ArrowRight className="size-3.5" />
                    </Link>
                  </Button>
                ) : null}
              </div>
            </div>
          ) : null}
          {status === "succeeded" && effectiveProjectId ? (
            <div className="relative mt-3">
              <Button asChild variant="secondary" size="sm">
                <Link href={`/projects/${effectiveProjectId}`}>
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
