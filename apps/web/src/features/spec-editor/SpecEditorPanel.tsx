"use client";

import { LoaderCircle, Redo2, RotateCcw, Undo2 } from "lucide-react";
import { useState } from "react";
import { apiErrorMessage, conflictVersion } from "@/shared/api/errors";
import { usePatchSpec } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import type { ColorPairKey } from "@/shared/spec/colors";
import { contrastForTheme } from "@/shared/spec/colors";
import { createJsonPatch } from "@/shared/spec/patch";
import { parseDesignSystemSpec } from "@/shared/spec/schema";
import { Button } from "@/shared/ui/button";
import { toast } from "@/shared/ui/toast";
import { useStudioStore } from "@/features/studio/useStudioStore";
import { contrastMessage } from "./contrastText";
import { TokenField } from "./TokenField";
import { tokenGroups } from "./tokenGroups";
import { useSpecStore } from "./useSpecStore";

const pairLabels: Record<ColorPairKey, string> = {
  text_primary_background: ru.studio.editor.contrastTextPrimaryBackground,
  text_primary_surface: ru.studio.editor.contrastTextPrimarySurface,
  text_secondary_background: ru.studio.editor.contrastTextSecondaryBackground,
  text_secondary_surface: ru.studio.editor.contrastTextSecondarySurface,
  text_muted_background: ru.studio.editor.contrastTextMutedBackground,
  primary_foreground_primary: ru.studio.editor.contrastPrimaryForegroundPrimary,
  danger_surface: ru.studio.editor.contrastDangerSurface,
  success_surface: ru.studio.editor.contrastSuccessSurface,
  warning_surface: ru.studio.editor.contrastWarningSurface,
};

export function SpecEditorPanel() {
  const spec = useSpecStore((state) => state.spec);
  const baseline = useSpecStore((state) => state.baseline);
  const serverVersion = useSpecStore((state) => state.serverVersion);
  const dirty = useSpecStore((state) => state.dirty);
  const past = useSpecStore((state) => state.past);
  const future = useSpecStore((state) => state.future);
  const error = useSpecStore((state) => state.error);
  const markSaved = useSpecStore((state) => state.markSaved);
  const changeToken = useSpecStore((state) => state.changeToken);
  const undo = useSpecStore((state) => state.undo);
  const redo = useSpecStore((state) => state.redo);
  const resetToBaseline = useSpecStore((state) => state.resetToBaseline);
  const projectId = useStudioStore((state) => state.currentProjectId);
  const { activeWorkspaceId } = useActiveWorkspace();
  const patchSpec = usePatchSpec(activeWorkspaceId, projectId ?? "");
  const [saveError, setSaveError] = useState<string | null>(null);
  const checks = contrastForTheme(spec, spec.meta.default_theme);
  const e = ru.studio.editor;
  const themeLabel = spec.meta.default_theme === "dark" ? e.themeDark : e.themeLight;

  const handleSave = () => {
    if (!projectId || serverVersion === null) {
      return;
    }
    setSaveError(null);
    const patch = createJsonPatch(baseline, spec);
    if (patch.length === 0) {
      return;
    }
    patchSpec.mutate(
      { version: serverVersion, patch },
      {
        onSuccess: (record) => {
          const parsed = parseDesignSystemSpec(record.content);
          if (parsed) {
            markSaved(parsed, record.version);
          }
          toast({ title: e.saved, variant: "success", durationMs: 2500 });
        },
        onError: (mutationError) => {
          const currentVersion = conflictVersion(mutationError);
          setSaveError(currentVersion === null ? apiErrorMessage(mutationError) : e.saveConflict);
        },
      },
    );
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">{e.title}</h3>
          <p className="text-muted mt-1 max-w-prose text-xs leading-relaxed">{e.description}</p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <Button
            type="button"
            variant="secondary"
            size="icon-sm"
            aria-label={e.undo}
            title={e.undo}
            disabled={past.length === 0}
            onClick={undo}
          >
            <Undo2 className="size-4" />
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="icon-sm"
            aria-label={e.redo}
            title={e.redo}
            disabled={future.length === 0}
            onClick={redo}
          >
            <Redo2 className="size-4" />
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={resetToBaseline}>
            <RotateCcw className="size-4" />
            {e.reset}
          </Button>
        </div>
      </div>
      {error ? (
        <p
          role="alert"
          className="border-danger/40 bg-danger/10 text-danger rounded-xl border px-3 py-2 text-xs"
        >
          {error.kind === "contrast"
            ? contrastMessage(error.issue?.ratio, error.issue?.required)
            : e.errorSchema}
        </p>
      ) : null}
      {tokenGroups.map((group) => (
        <section key={group.id} aria-labelledby={`token-group-${group.id}`}>
          <h3
            id={`token-group-${group.id}`}
            className="text-muted text-[11px] font-semibold tracking-wide uppercase"
          >
            {group.title}
          </h3>
          <div className="mt-2.5 grid gap-x-4 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
            {group.fields.map((field) => (
              <TokenField
                key={field.id}
                id={field.id}
                label={field.label}
                path={field.path}
                value={field.value(spec.tokens)}
                kind={field.kind}
                unit={field.unit}
                error={error}
                onCommit={changeToken}
              />
            ))}
          </div>
        </section>
      ))}
      <section aria-labelledby="token-group-contrast">
        <h3
          id="token-group-contrast"
          className="text-muted text-[11px] font-semibold tracking-wide uppercase"
        >
          {e.contrastLabel} · {themeLabel}
        </h3>
        <div className="mt-2.5 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {checks.map((check) => {
            const passed = check.ratio + 1e-9 >= spec.accessibility.min_contrast;
            return (
              <div
                key={check.key}
                className="border-border bg-surface flex items-center justify-between gap-2 rounded-xl border px-3 py-2"
              >
                <span className="text-muted truncate text-[11px]">{pairLabels[check.key]}</span>
                <span
                  className={cn(
                    "shrink-0 text-xs font-medium",
                    passed ? "text-success" : "text-danger",
                  )}
                >
                  {check.ratio.toFixed(2)}:1 {passed ? e.contrastPass : e.contrastFail}
                </span>
              </div>
            );
          })}
        </div>
      </section>
      {projectId && serverVersion !== null ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            disabled={!dirty || patchSpec.isPending}
            onClick={handleSave}
          >
            {patchSpec.isPending ? (
              <>
                <LoaderCircle className="animate-spin motion-reduce:animate-none" />
                {e.saving}
              </>
            ) : (
              e.save
            )}
          </Button>
          {saveError ? (
            <p role="alert" className="text-danger text-xs">
              {saveError}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
