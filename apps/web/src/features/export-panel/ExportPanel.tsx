"use client";

import { ArrowRight, LayoutTemplate, LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { apiErrorCode, apiErrorMessage, isUpgradeError } from "@/shared/api/errors";
import { api } from "@/shared/api/endpoints";
import { useCreateProject, useGenerationHistory } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { toAssetsReport, toChecklistReport } from "@/shared/api/reports";
import type { ExportFormat, ExportJob, SpecRecord } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { downloadBlob } from "@/shared/lib/download";
import { createJsonPatch } from "@/shared/spec/patch";
import { Button } from "@/shared/ui/button";
import { Switch } from "@/shared/ui/switch";
import { toast, useToastStore } from "@/shared/ui/toast";
import { UpgradeNotice } from "@/shared/ui/upgrade-notice";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { useStudioStore } from "@/features/studio/useStudioStore";
import { ExportFormatList } from "./ExportFormatList";
import { QualityReportPanel } from "./QualityReportPanel";

export function ExportPanel() {
  const spec = useSpecStore((state) => state.spec);
  const baseline = useSpecStore((state) => state.baseline);
  const serverVersion = useSpecStore((state) => state.serverVersion);
  const dirty = useSpecStore((state) => state.dirty);
  const markSaved = useSpecStore((state) => state.markSaved);
  const { activeWorkspaceId } = useActiveWorkspace();
  const currentProjectId = useStudioStore((state) => state.currentProjectId);
  const selectedPresetId = useStudioStore((state) => state.selectedPresetId);
  const setCurrentProjectId = useStudioStore((state) => state.setCurrentProjectId);
  const setPreviewTab = useStudioStore((state) => state.setPreviewTab);
  const createProject = useCreateProject(activeWorkspaceId);
  const historyQuery = useGenerationHistory(activeWorkspaceId, currentProjectId);
  const latestRun = historyQuery.data?.[0] ?? null;
  const checklistReport = toChecklistReport(latestRun?.checklist_report);
  const assetsReport = toAssetsReport(latestRun?.assets_report);
  const [format, setFormat] = useState<ExportFormat>("react");
  const [includeProject, setIncludeProject] = useState(true);
  const [connectAgent, setConnectAgent] = useState(true);
  const [includeExamples, setIncludeExamples] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [lastJob, setLastJob] = useState<ExportJob | null>(null);
  const [pending, setPending] = useState(false);
  const s = ru.studio.side;
  const upgrade = error !== null && isUpgradeError(error);

  const ensureSpec = async (projectId: string): Promise<SpecRecord> => {
    let record: SpecRecord | null = null;
    try {
      record = await api.projectSpec(projectId);
    } catch (projectError) {
      if (apiErrorCode(projectError) !== "not_found") {
        throw projectError;
      }
    }
    if (!record) {
      const applied = await api.applyPreset(projectId, selectedPresetId);
      const appliedRecord: SpecRecord = {
        id: applied.id,
        workspace_id: activeWorkspaceId ?? "",
        project_id: applied.project_id,
        version: applied.version,
        content: applied.content,
        openspec: applied.openspec,
        created_at: applied.created_at,
        updated_at: applied.updated_at,
      };
      const patch = createJsonPatch(appliedRecord.content, spec);
      if (patch.length > 0) {
        const patched = await api.patchSpec(projectId, {
          version: appliedRecord.version,
          patch,
        });
        markSaved(spec, patched.version);
        return patched;
      }
      markSaved(spec, appliedRecord.version);
      return appliedRecord;
    }
    if (dirty && serverVersion === record.version) {
      const patch = createJsonPatch(baseline, spec);
      if (patch.length > 0) {
        const patched = await api.patchSpec(projectId, { version: record.version, patch });
        markSaved(spec, patched.version);
        return patched;
      }
    }
    return record;
  };

  const download = async (projectId: string, job: ExportJob) => {
    try {
      const blob = await api.downloadExport(projectId, job.id);
      downloadBlob(`ui-forge-export-${job.id}.zip`, blob);
      toast({ title: s.downloadDone, variant: "success", durationMs: 2500 });
    } catch (downloadError) {
      toast({
        title: s.downloadError,
        description: apiErrorMessage(downloadError),
        variant: "error",
      });
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeWorkspaceId) {
      return;
    }
    setError(null);
    setPending(true);
    try {
      let projectId = currentProjectId;
      if (!projectId) {
        const project = await createProject.mutateAsync({ name: spec.meta.name });
        projectId = project.id;
        setCurrentProjectId(project.id);
      }
      await ensureSpec(projectId);
      const job = await api.buildExport(projectId);
      setLastJob(job);
      if (job.incomplete) {
        toast({
          title: s.incompleteTitle,
          description: `${s.incompleteText} ${job.missing_components.join(", ")}`,
          variant: "error",
          durationMs: 7000,
        });
        return;
      }
      let toastId = 0;
      const action = (
        <div className="flex items-center gap-2 text-xs">
          <button
            type="button"
            onClick={() => {
              void download(projectId, job);
              useToastStore.getState().dismiss(toastId);
            }}
            className="focus-visible:ring-ring rounded font-medium text-[color:var(--accent-text)] hover:underline focus-visible:ring-2 focus-visible:outline-none"
          >
            {s.successDownload}
          </button>
          <Link
            href="/agents"
            onClick={() => useToastStore.getState().dismiss(toastId)}
            className="focus-visible:ring-ring rounded font-medium text-[color:var(--accent-text)] hover:underline focus-visible:ring-2 focus-visible:outline-none"
          >
            {s.successIde}
          </Link>
        </div>
      );
      toastId = toast({ title: s.successTitle, variant: "success", durationMs: 8000, action });
    } catch (mutationError) {
      setError(mutationError);
      toast({
        title: s.error,
        description: apiErrorMessage(mutationError),
        variant: "error",
      });
    } finally {
      setPending(false);
    }
  };

  return (
    <div>
      <h2 className="text-lg font-semibold">{s.exportTitle}</h2>
      <p className="text-muted mt-1 text-xs leading-relaxed">{s.exportDescription}</p>
      <form className="mt-1" onSubmit={handleSubmit}>
        <ExportFormatList format={format} onChange={setFormat} />
        <p className="text-muted mt-4 text-[11px] font-medium tracking-wide uppercase">
          {s.optionsLabel}
        </p>
        <div className="mt-2 space-y-2.5">
          <div className="flex items-center justify-between gap-3">
            <label htmlFor="export-include-project" className="text-sm">
              {s.optionIncludeProject}
            </label>
            <Switch
              id="export-include-project"
              checked={includeProject}
              onCheckedChange={setIncludeProject}
            />
          </div>
          <div className="flex items-center justify-between gap-3">
            <label htmlFor="export-connect-agent" className="text-sm">
              {s.optionConnectAgent}
            </label>
            <Switch
              id="export-connect-agent"
              checked={connectAgent}
              onCheckedChange={setConnectAgent}
            />
          </div>
          <div className="flex items-center justify-between gap-3">
            <label htmlFor="export-include-examples" className="text-sm">
              {s.optionIncludeExamples}
            </label>
            <Switch
              id="export-include-examples"
              checked={includeExamples}
              onCheckedChange={setIncludeExamples}
            />
          </div>
        </div>
        {lastJob?.incomplete ? (
          <div
            role="alert"
            className="border-warning/40 bg-warning/10 text-muted mt-3 rounded-xl border p-2.5 text-xs"
          >
            <p className="text-foreground font-medium">{s.incompleteTitle}</p>
            <p className="mt-1">
              {s.incompleteText} {lastJob.missing_components.join(", ")}
            </p>
          </div>
        ) : null}
        <button
          type="button"
          onClick={() => setPreviewTab("demo")}
          className="border-border bg-surface focus-visible:ring-ring mt-4 inline-flex w-full items-center justify-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium transition-colors hover:border-primary/40 focus-visible:ring-2 focus-visible:outline-none"
        >
          <LayoutTemplate className="size-4" />
          {ru.studio.quality.demoLink}
        </button>
        <QualityReportPanel
          checklistReport={checklistReport}
          assetsReport={assetsReport}
        />
        {upgrade && error ? (
          <UpgradeNotice
            className="mt-3"
            title={ru.studio.generation.limitTitle}
            message={ru.newProject.limitText}
          />
        ) : error ? (
          <p role="alert" className="text-danger mt-3 text-xs">
            {apiErrorMessage(error)}
          </p>
        ) : null}
        <Button
          type="submit"
          size="lg"
          className="mt-4 w-full"
          disabled={pending || !activeWorkspaceId}
        >
          {pending ? (
            <>
              <LoaderCircle className="animate-spin motion-reduce:animate-none" />
              {s.submitting}
            </>
          ) : (
            <>
              {s.submit}
              <ArrowRight className="size-4" />
            </>
          )}
        </Button>
      </form>
    </div>
  );
}
