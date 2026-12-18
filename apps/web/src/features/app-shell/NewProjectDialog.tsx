"use client";

import { Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { apiErrorMessage, isUpgradeError } from "@/shared/api/errors";
import { api } from "@/shared/api/endpoints";
import { useCreateProject, usePresets } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { presetDefinitions } from "@/shared/spec/presets";
import { useStudioStore } from "@/features/studio/useStudioStore";
import { Button } from "@/shared/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/shared/ui/dialog";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { toast } from "@/shared/ui/toast";
import { UpgradeNotice } from "@/shared/ui/upgrade-notice";

export function NewProjectDialog() {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [presetId, setPresetId] = useState(presetDefinitions[0]?.id ?? "builtin:saas-modern");
  const [formError, setFormError] = useState<string | null>(null);
  const [upgrade, setUpgrade] = useState(false);
  const router = useRouter();
  const { activeWorkspaceId } = useActiveWorkspace();
  const presetsQuery = usePresets();
  const createProject = useCreateProject(activeWorkspaceId);
  const setCurrentProjectId = useStudioStore((state) => state.setCurrentProjectId);
  const presets = presetsQuery.data ?? [];

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed.length < 2) {
      setFormError(ru.newProject.invalidName);
      return;
    }
    setFormError(null);
    setUpgrade(false);
    try {
      const project = await createProject.mutateAsync({ name: trimmed });
      if (presetId) {
        await api.applyPreset(project.id, presetId);
      }
      setCurrentProjectId(project.id);
      toast({ title: ru.newProject.success, description: project.name, variant: "success" });
      setOpen(false);
      setName("");
      router.push(`/projects/${project.id}`);
    } catch (mutationError) {
      if (isUpgradeError(mutationError)) {
        setUpgrade(true);
      }
      setFormError(apiErrorMessage(mutationError));
    }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button className="px-3 sm:px-4">
          <Plus className="size-4" />
          <span className="sr-only sm:not-sr-only">{ru.topbar.newProject}</span>
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>{ru.newProject.title}</DialogTitle>
        <DialogDescription>{ru.newProject.description}</DialogDescription>
        <form className="mt-4 space-y-4" onSubmit={handleSubmit}>
          <div className="space-y-2">
            <Label htmlFor="new-project-name">{ru.newProject.name}</Label>
            <Input
              id="new-project-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder={ru.newProject.namePlaceholder}
              autoComplete="off"
              aria-invalid={Boolean(formError)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="new-project-preset">{ru.studio.presets.title}</Label>
            <select
              id="new-project-preset"
              value={presetId}
              onChange={(event) => setPresetId(event.target.value)}
              className="border-border bg-surface text-foreground focus-visible:border-primary focus-visible:ring-primary/25 h-10 w-full rounded-xl border px-3 text-base focus-visible:ring-2 focus-visible:outline-none sm:text-sm"
            >
              {presets.map((preset) => (
                <option key={preset.id} value={preset.id}>
                  {preset.name}
                </option>
              ))}
            </select>
          </div>
          {upgrade ? (
            <UpgradeNotice
              title={ru.studio.generation.limitTitle}
              message={ru.newProject.limitText}
            />
          ) : null}
          {formError && !upgrade ? (
            <p role="alert" className="text-danger text-sm">
              {formError}
            </p>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setOpen(false)}
              disabled={createProject.isPending}
            >
              {ru.actions.cancel}
            </Button>
            <Button type="submit" disabled={createProject.isPending || !activeWorkspaceId}>
              {createProject.isPending ? ru.newProject.submitting : ru.newProject.submit}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
