"use client";

import { LoaderCircle, Send, Sparkles } from "lucide-react";
import Link from "next/link";
import { useState, type KeyboardEvent } from "react";
import { apiErrorCode, apiErrorMessage, isUpgradeError } from "@/shared/api/errors";
import { useSubscription } from "@/shared/api/hooks/useBilling";
import { useCreateProject, useStartGeneration } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { api } from "@/shared/api/endpoints";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { Button } from "@/shared/ui/button";
import { Textarea } from "@/shared/ui/textarea";
import { toast } from "@/shared/ui/toast";
import { useStudioStore } from "@/features/studio/useStudioStore";

export function PromptComposer() {
  const prompt = useStudioStore((state) => state.prompt);
  const setPrompt = useStudioStore((state) => state.setPrompt);
  const selectedTags = useStudioStore((state) => state.selectedTags);
  const toggleTag = useStudioStore((state) => state.toggleTag);
  const referenceFiles = useStudioStore((state) => state.referenceFiles);
  const currentProjectId = useStudioStore((state) => state.currentProjectId);
  const setCurrentProjectId = useStudioStore((state) => state.setCurrentProjectId);
  const setActiveRunId = useStudioStore((state) => state.setActiveRunId);
  const clearReferences = useStudioStore((state) => state.clearReferences);
  const setLastSubmittedPrompt = useStudioStore((state) => state.setLastSubmittedPrompt);
  const { activeWorkspaceId } = useActiveWorkspace();
  const subscription = useSubscription(activeWorkspaceId);
  const createProject = useCreateProject(activeWorkspaceId);
  const startGeneration = useStartGeneration(activeWorkspaceId);
  const [error, setError] = useState<unknown>(null);
  const subscriptionData = subscription.data;
  const limitReached = Boolean(
    subscriptionData &&
    subscriptionData.usage.generations >= subscriptionData.limits.generations_per_month,
  );
  const pending = createProject.isPending || startGeneration.isPending;
  const canSubmit =
    prompt.trim().length >= 4 && !pending && !limitReached && Boolean(activeWorkspaceId);
  const c = ru.studio.create;
  const g = ru.studio.generation;
  const upgradeError = error !== null && isUpgradeError(error);

  const submit = async () => {
    if (!canSubmit) {
      return;
    }
    setError(null);
    try {
      let projectId = currentProjectId;
      if (!projectId) {
        const project = await createProject.mutateAsync({
          name: g.projectName,
          description: prompt.trim().slice(0, 200),
        });
        projectId = project.id;
        setCurrentProjectId(project.id);
      }
      let referenceIds: string[] = [];
      if (referenceFiles.length > 0) {
        const uploaded = await api.uploadReferences(projectId, referenceFiles);
        referenceIds = uploaded.data.map((item) => item.id);
      }
      const run = await startGeneration.mutateAsync({
        projectId,
        payload: { prompt: prompt.trim(), referenceIds },
      });
      setActiveRunId(run.id);
      setLastSubmittedPrompt(prompt.trim());
      clearReferences();
    } catch (submitError) {
      setError(submitError);
      if (apiErrorCode(submitError) === "limit_exceeded") {
        void subscription.refetch();
      }
      toast({ title: g.errorToast, variant: "error" });
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      void submit();
    }
  };

  return (
    <div>
      <div className="flex items-center gap-2">
        <Sparkles className="size-5 text-[color:var(--accent-text)]" />
        <h1 className="text-[17px] font-semibold tracking-tight">{c.title}</h1>
      </div>
      <p className="text-muted mt-1 text-xs">{c.subtitle}</p>
      <div className="relative mt-3">
        <label htmlFor="studio-prompt" className="sr-only">
          {c.promptLabel}
        </label>
        <Textarea
          id="studio-prompt"
          value={prompt}
          onChange={(event) => {
            setPrompt(event.target.value);
            if (error) {
              setError(null);
            }
          }}
          onKeyDown={handleKeyDown}
          placeholder={c.promptPlaceholder}
          rows={4}
          aria-describedby={error ? "studio-prompt-error" : undefined}
          className="border-border bg-surface min-h-[112px] pr-14 leading-relaxed"
        />
        <Button
          type="button"
          size="icon"
          aria-label={c.send}
          title={c.send}
          onClick={() => void submit()}
          disabled={!canSubmit}
          className="absolute right-2.5 bottom-2.5 size-9 rounded-xl"
        >
          {pending ? (
            <LoaderCircle className="animate-spin motion-reduce:animate-none" />
          ) : (
            <Send className="size-4" />
          )}
        </Button>
      </div>
      <div role="group" aria-label={c.tagsLabel} className="mt-2.5 flex flex-wrap gap-1.5">
        {c.tags.map((tag) => {
          const active = selectedTags.includes(tag);
          return (
            <button
              key={tag}
              type="button"
              aria-pressed={active}
              onClick={() => toggleTag(tag)}
              className={cn(
                "focus-visible:ring-ring rounded-full border px-2 py-1.5 text-[11px] font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none sm:px-2.5 sm:py-1 sm:text-xs",
                active
                  ? "border-primary/60 bg-primary/20 text-foreground"
                  : "border-border bg-surface text-muted hover:border-primary/40 hover:text-foreground",
              )}
            >
              {tag}
            </button>
          );
        })}
      </div>
      {limitReached ? (
        <div role="alert" className="border-warning/40 bg-warning/10 mt-3 rounded-xl border p-3">
          <p className="text-xs font-medium">{g.limitTitle}</p>
          <p className="text-muted mt-1 text-xs leading-relaxed">{g.limitText}</p>
          <Button asChild size="sm" className="mt-2">
            <Link href="/pricing">{g.upgrade}</Link>
          </Button>
        </div>
      ) : null}
      {error ? (
        <p id="studio-prompt-error" role="alert" className="text-danger mt-2 text-xs">
          {apiErrorMessage(error)}
          {upgradeError ? (
            <>
              {" "}
              <Link href="/pricing" className="underline">
                {g.upgrade}
              </Link>
            </>
          ) : null}
        </p>
      ) : null}
    </div>
  );
}
