"use client";

import { ArrowLeft, Layers } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { apiErrorCode } from "@/shared/api/errors";
import { useProject, useProjectSpec } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { formatDateTime } from "@/shared/lib/format";
import { parseDesignSystemSpec } from "@/shared/spec/schema";
import { SidePanel } from "@/features/export-panel/SidePanel";
import { PreviewPanel } from "@/features/preview/PreviewPanel";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { useStudioStore } from "@/features/studio/useStudioStore";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";

export function ProjectDetailView({ projectId }: { projectId: string }) {
  const { activeWorkspaceId } = useActiveWorkspace();
  const projectQuery = useProject(activeWorkspaceId, projectId);
  const specQuery = useProjectSpec(activeWorkspaceId, projectId);
  const loadServerSpec = useSpecStore((state) => state.loadServerSpec);
  const setCurrentProjectId = useStudioStore((state) => state.setCurrentProjectId);
  const loadedRef = useRef<string | null>(null);
  const detail = projectQuery.data;
  const specRecord = specQuery.data;
  const d = ru.pages.projectDetail;
  const p = ru.pages.projects;

  useEffect(() => {
    if (!projectQuery.data) {
      return;
    }
    setCurrentProjectId(projectQuery.data.id);
  }, [projectQuery.data, setCurrentProjectId]);

  useEffect(() => {
    if (!specRecord) {
      return;
    }
    const key = `${specRecord.project_id}:${specRecord.version}`;
    if (loadedRef.current === key) {
      return;
    }
    const parsed = parseDesignSystemSpec(specRecord.content);
    if (!parsed) {
      return;
    }
    loadedRef.current = key;
    loadServerSpec(parsed, specRecord.version);
  }, [specRecord, loadServerSpec]);

  if (projectQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24 w-full max-w-xl" />
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
          <Skeleton className="h-[560px] w-full" />
          <Skeleton className="h-[560px] w-full" />
        </div>
      </div>
    );
  }

  if (projectQuery.isError || !detail) {
    const notFound = apiErrorCode(projectQuery.error) === "not_found";
    return (
      <div className="surface-card max-w-xl p-6">
        <h1 className="text-lg font-semibold">{notFound ? d.notFound : d.error}</h1>
        <p className="text-muted mt-2 text-sm leading-relaxed">
          {notFound ? d.notFoundText : ru.states.error}
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          {!notFound ? (
            <Button type="button" variant="secondary" onClick={() => void projectQuery.refetch()}>
              {ru.states.retry}
            </Button>
          ) : null}
          <Button asChild>
            <Link href="/projects">{d.back}</Link>
          </Button>
        </div>
      </div>
    );
  }

  const specMissing = specQuery.isError && apiErrorCode(specQuery.error) === "not_found";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <Link
            href="/projects"
            className="text-muted hover:text-foreground focus-visible:ring-ring inline-flex items-center gap-1.5 rounded text-xs focus-visible:ring-2 focus-visible:outline-none"
          >
            <ArrowLeft className="size-3.5" />
            {d.back}
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <span className="bg-primary/15 grid size-9 shrink-0 place-items-center rounded-xl text-[color:var(--accent-text)]">
              <Layers className="size-[18px]" />
            </span>
            <h1 className="text-fluid-title font-semibold">{detail.name}</h1>
          </div>
          {detail.description ? (
            <p className="text-muted mt-2 max-w-2xl text-sm leading-relaxed">
              {detail.description}
            </p>
          ) : null}
          <p className="text-muted mt-1 text-xs">
            {p.updated}: {formatDateTime(detail.updated_at)}
          </p>
        </div>
      </div>
      {specMissing ? (
        <div className="surface-card max-w-xl p-6">
          <h2 className="text-base font-semibold">{d.specMissingTitle}</h2>
          <p className="text-muted mt-2 text-sm leading-relaxed">{d.specMissingText}</p>
          <Button asChild className="mt-4">
            <Link href="/">{ru.studio.generation.projectName}</Link>
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
          <PreviewPanel />
          <SidePanel />
        </div>
      )}
    </div>
  );
}
