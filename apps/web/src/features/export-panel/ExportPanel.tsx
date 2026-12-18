"use client";

import { ArrowRight, LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { apiErrorMessage } from "@/shared/api/errors";
import { useCreateProject, useExportProject } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import type { ExportFormat, ExportJob } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { downloadTextFile } from "@/shared/lib/download";
import { Button } from "@/shared/ui/button";
import { Switch } from "@/shared/ui/switch";
import { toast, useToastStore } from "@/shared/ui/toast";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { useStudioStore } from "@/features/studio/useStudioStore";
import { buildExportBundle } from "./exportBundle";
import { ExportFormatList } from "./ExportFormatList";

export function ExportPanel() {
  const spec = useSpecStore((state) => state.spec);
  const { activeWorkspaceId } = useActiveWorkspace();
  const currentProjectId = useStudioStore((state) => state.currentProjectId);
  const selectedPresetId = useStudioStore((state) => state.selectedPresetId);
  const setCurrentProjectId = useStudioStore((state) => state.setCurrentProjectId);
  const createProject = useCreateProject(activeWorkspaceId);
  const exportProject = useExportProject();
  const [format, setFormat] = useState<ExportFormat>("react");
  const [includeProject, setIncludeProject] = useState(true);
  const [connectAgent, setConnectAgent] = useState(true);
  const [includeExamples, setIncludeExamples] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastJob, setLastJob] = useState<ExportJob | null>(null);
  const s = ru.studio.side;
  const pending = createProject.isPending || exportProject.isPending;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeWorkspaceId) {
      return;
    }
    setError(null);
    try {
      let projectId = currentProjectId;
      if (!projectId) {
        const project = await createProject.mutateAsync({
          name: spec.meta.name,
          presetId: selectedPresetId,
        });
        projectId = project.id;
        setCurrentProjectId(project.id);
      }
      const job = await exportProject.mutateAsync({
        projectId,
        payload: { format, includeProject, connectAgent, includeExamples, spec },
      });
      setLastJob(job);
      if (job.status === "incomplete") {
        toast({
          title: s.incompleteTitle,
          description: `${s.incompleteText} ${job.missingComponents.join(", ")}`,
          variant: "error",
          durationMs: 7000,
        });
        return;
      }
      const bundle = buildExportBundle({
        spec,
        format,
        includeProject,
        connectAgent,
        includeExamples,
      });
      const filename = `ui-forge-${spec.meta.slug}-${format}.json`;
      let toastId = 0;
      const action = (
        <div className="flex items-center gap-2 text-xs">
          <button
            type="button"
            onClick={() => {
              downloadTextFile(filename, JSON.stringify(bundle, null, 2));
              useToastStore.getState().dismiss(toastId);
              toast({ title: s.downloadDone, variant: "info", durationMs: 2000 });
            }}
            className="focus-visible:ring-ring rounded font-medium text-[color:var(--accent-text)] hover:underline focus-visible:ring-2 focus-visible:outline-none"
          >
            {s.successDownload}
          </button>
          <span aria-hidden="true" className="text-muted">
            ·
          </span>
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
      const message = apiErrorMessage(mutationError);
      setError(message);
      toast({ title: s.error, description: message, variant: "error" });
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
        {lastJob?.status === "incomplete" ? (
          <div
            role="alert"
            className="border-warning/40 bg-warning/10 text-muted mt-3 rounded-xl border p-2.5 text-xs"
          >
            <p className="text-foreground font-medium">{s.incompleteTitle}</p>
            <p className="mt-1">
              {s.incompleteText} {lastJob.missingComponents.join(", ")}
            </p>
          </div>
        ) : null}
        {error ? (
          <p role="alert" className="text-danger mt-3 text-xs">
            {error}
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
