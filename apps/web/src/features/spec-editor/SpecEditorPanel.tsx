"use client";

import { Redo2, RotateCcw, Undo2 } from "lucide-react";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { contrastFor } from "@/shared/spec/colors";
import { Button } from "@/shared/ui/button";
import { contrastMessage } from "./contrastText";
import { TokenField } from "./TokenField";
import { tokenGroups } from "./tokenGroups";
import { useSpecStore } from "./useSpecStore";

export function SpecEditorPanel() {
  const spec = useSpecStore((state) => state.spec);
  const past = useSpecStore((state) => state.past);
  const future = useSpecStore((state) => state.future);
  const error = useSpecStore((state) => state.error);
  const changeToken = useSpecStore((state) => state.changeToken);
  const undo = useSpecStore((state) => state.undo);
  const redo = useSpecStore((state) => state.redo);
  const resetToBaseline = useSpecStore((state) => state.resetToBaseline);
  const contrast = contrastFor(spec);
  const e = ru.studio.editor;
  const contrastRows: Array<[string, number]> = [
    [e.contrastTextOnBackground, contrast.textOnBackground],
    [e.contrastMutedOnBackground, contrast.mutedOnBackground],
    [e.contrastOnPrimaryOnPrimary, contrast.onPrimaryOnPrimary],
  ];
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">{e.title}</h3>
          <p className="text-muted mt-1 max-w-prose text-xs leading-relaxed">{e.description}</p>
        </div>
        <div className="flex items-center gap-1.5">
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
          {e.contrastLabel}
        </h3>
        <div className="mt-2.5 grid gap-2 sm:grid-cols-3">
          {contrastRows.map(([label, ratio]) => (
            <div
              key={label}
              className="border-border bg-surface flex items-center justify-between gap-2 rounded-xl border px-3 py-2"
            >
              <span className="text-muted truncate text-[11px]">{label}</span>
              <span
                className={cn(
                  "shrink-0 text-xs font-medium",
                  ratio >= 4.5 ? "text-success" : "text-danger",
                )}
              >
                {ratio}:1 {ratio >= 4.5 ? e.contrastPass : e.contrastFail}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
