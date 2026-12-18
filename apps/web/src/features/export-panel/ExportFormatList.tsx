"use client";

import { Atom, Check, Triangle, Wind, type LucideIcon } from "lucide-react";
import type { ExportFormat } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";

interface FormatOption {
  id: ExportFormat;
  label: string;
  hint: string;
  icon: LucideIcon;
  iconClass: string;
}

const formats: FormatOption[] = [
  {
    id: "react",
    label: ru.studio.side.react,
    hint: ru.studio.side.reactHint,
    icon: Atom,
    iconClass: "text-[#61dafb]",
  },
  {
    id: "astro",
    label: ru.studio.side.astro,
    hint: ru.studio.side.astroHint,
    icon: Triangle,
    iconClass: "text-foreground",
  },
  {
    id: "tailwind",
    label: ru.studio.side.tailwind,
    hint: ru.studio.side.tailwindHint,
    icon: Wind,
    iconClass: "text-[#38bdf8]",
  },
];

interface ExportFormatListProps {
  format: ExportFormat;
  onChange: (format: ExportFormat) => void;
}

export function ExportFormatList({ format, onChange }: ExportFormatListProps) {
  return (
    <div role="radiogroup" aria-label={ru.studio.side.formatsLabel} className="mt-3 space-y-2">
      {formats.map((item) => {
        const Icon = item.icon;
        const checked = format === item.id;
        return (
          <button
            key={item.id}
            type="button"
            role="radio"
            aria-checked={checked}
            onClick={() => onChange(item.id)}
            className={cn(
              "focus-visible:ring-ring flex w-full items-center gap-3 rounded-xl border p-3 text-left transition-colors focus-visible:ring-2 focus-visible:outline-none",
              checked
                ? "border-primary bg-primary/10"
                : "border-border bg-surface/40 hover:border-primary/40",
            )}
          >
            <span className="bg-surface-raised grid size-9 shrink-0 place-items-center rounded-lg">
              <Icon className={cn("size-5", item.iconClass)} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-medium">{item.label}</span>
              <span className="text-muted mt-0.5 block text-[11px] leading-snug">{item.hint}</span>
            </span>
            <span
              className={cn(
                "grid size-5 shrink-0 place-items-center rounded-full border",
                checked ? "border-primary bg-primary text-primary-foreground" : "border-border",
              )}
            >
              {checked ? <Check className="size-3" /> : null}
            </span>
          </button>
        );
      })}
    </div>
  );
}
