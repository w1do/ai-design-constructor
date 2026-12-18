"use client";

import { useState } from "react";
import { ru } from "@/shared/config/ru";
import { Input } from "@/shared/ui/input";
import { hexColorPattern } from "@/shared/spec/schema";
import { contrastMessage } from "./contrastText";
import type { SpecEditError } from "./useSpecStore";

interface TokenFieldProps {
  id: string;
  label: string;
  path: string;
  value: string | number;
  kind: "color" | "text" | "number";
  unit?: string;
  error: SpecEditError | null;
  onCommit: (path: string, value: string | number) => boolean;
}

export function TokenField({
  id,
  label,
  path,
  value,
  kind,
  unit,
  error,
  onCommit,
}: TokenFieldProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const shown = draft ?? String(value);
  const storeMessage =
    error && error.path === path
      ? error.kind === "contrast"
        ? contrastMessage(error.issue?.ratio, error.issue?.required)
        : ru.studio.editor.errorSchema
      : null;
  const message = localError ?? storeMessage;
  const safeSwatch = hexColorPattern.test(shown.trim())
    ? shown.trim()
    : typeof value === "string" && hexColorPattern.test(value)
      ? value
      : "transparent";

  const commit = () => {
    if (draft === null) {
      return;
    }
    const raw = draft.trim();
    if (kind === "number") {
      const parsed = Number(raw.replace(",", "."));
      if (raw === "" || !Number.isFinite(parsed)) {
        setLocalError(ru.studio.editor.errorSchema);
        return;
      }
      if (parsed === value) {
        setLocalError(null);
        setDraft(null);
        return;
      }
      const ok = onCommit(path, parsed);
      if (ok) {
        setLocalError(null);
        setDraft(null);
      }
      return;
    }
    if (raw === String(value)) {
      setLocalError(null);
      setDraft(null);
      return;
    }
    const ok = onCommit(path, raw);
    if (ok) {
      setLocalError(null);
      setDraft(null);
    }
  };

  return (
    <div className="space-y-1">
      <label htmlFor={id} className="text-muted flex items-center justify-between gap-2 text-xs">
        <span className="truncate">{label}</span>
        {unit ? <span className="shrink-0 text-[10px] opacity-70">{unit}</span> : null}
      </label>
      <div className="flex items-center gap-2">
        {kind === "color" ? (
          <span
            aria-hidden="true"
            className="border-border size-9 shrink-0 rounded-lg border"
            style={{ backgroundColor: safeSwatch }}
          />
        ) : null}
        <Input
          id={id}
          value={shown}
          inputMode={kind === "number" ? "decimal" : undefined}
          spellCheck={false}
          autoComplete="off"
          onChange={(event) => {
            setDraft(event.target.value);
            if (localError) {
              setLocalError(null);
            }
          }}
          onFocus={() => {
            if (draft === null) {
              setDraft(String(value));
            }
          }}
          onBlur={commit}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              commit();
            } else if (event.key === "Escape") {
              setDraft(null);
              setLocalError(null);
            }
          }}
          aria-invalid={Boolean(message)}
          aria-describedby={message ? `${id}-error` : undefined}
          className="h-9 sm:text-xs"
        />
      </div>
      {message ? (
        <p id={`${id}-error`} role="alert" className="text-danger text-[11px] leading-snug">
          {message}
        </p>
      ) : null}
    </div>
  );
}
