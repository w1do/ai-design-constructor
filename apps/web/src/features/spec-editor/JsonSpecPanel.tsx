"use client";

import { Copy } from "lucide-react";
import { useMemo } from "react";
import { ru } from "@/shared/config/ru";
import { tokenizeJson, type JsonTokenKind } from "@/shared/lib/highlightJson";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { toast } from "@/shared/ui/toast";
import { useSpecStore } from "./useSpecStore";

const tokenClass: Record<JsonTokenKind, string> = {
  key: "text-[color:var(--accent-text)]",
  string: "text-success",
  number: "text-warning",
  literal: "text-[color:var(--accent-text)]",
  punctuation: "text-muted",
};

export function JsonSpecPanel() {
  const spec = useSpecStore((state) => state.spec);
  const json = useMemo(() => JSON.stringify(spec, null, 2), [spec]);
  const tokens = useMemo(() => tokenizeJson(json), [json]);
  const d = ru.studio.designSystem;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(json);
      toast({ title: d.copied, variant: "success", durationMs: 2500 });
    } catch {
      toast({ title: ru.errors.unknown_error, variant: "error" });
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">{d.title}</h3>
          <p className="text-muted mt-1 text-xs leading-relaxed">{d.description}</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Badge variant="primary">{spec.meta.name}</Badge>
            <Badge>v{spec.meta.version}</Badge>
            <Badge>
              {ru.studio.components.title}: {spec.components.length}
            </Badge>
            <Badge>{spec.meta.project_type}</Badge>
          </div>
        </div>
        <Button type="button" variant="secondary" size="sm" onClick={handleCopy}>
          <Copy className="size-4" />
          {d.copy}
        </Button>
      </div>
      <pre
        tabIndex={0}
        aria-label={`${d.title} ${spec.meta.name}`}
        className="border-border bg-surface text-foreground max-h-[min(620px,calc(100dvh-320px))] scrollbar-thin overflow-auto rounded-xl border p-4 font-mono text-[11px] leading-relaxed whitespace-pre sm:text-xs"
      >
        {tokens.map((token, index) => (
          <span key={index} className={tokenClass[token.kind]}>
            {token.text}
          </span>
        ))}
      </pre>
    </div>
  );
}
