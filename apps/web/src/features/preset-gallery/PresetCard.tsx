"use client";

import { Check } from "lucide-react";
import type { PresetSummary } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import type { DesignSystemSpec } from "@/shared/spec/schema";
import { PresetThumbnail } from "./PresetThumbnail";

interface PresetCardProps {
  preset: PresetSummary;
  spec: DesignSystemSpec | null;
  selected: boolean;
  onSelect: (preset: PresetSummary) => void;
}

export function PresetCard({ preset, spec, selected, onSelect }: PresetCardProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      aria-label={`${selected ? ru.studio.presets.selected : ru.studio.presets.select}: ${preset.name}`}
      onClick={() => onSelect(preset)}
      className={cn(
        "group focus-visible:ring-ring focus-visible:ring-offset-card relative w-full overflow-hidden rounded-xl border text-left transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none",
        selected ? "border-primary ring-primary ring-1" : "border-border hover:border-primary/50",
      )}
    >
      <PresetThumbnail spec={spec} />
      <span className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/35 to-transparent px-2 pt-6 pb-1.5 text-[11px] font-medium text-white">
        {preset.name}
      </span>
      {selected ? (
        <span className="bg-primary text-primary-foreground absolute top-1.5 right-1.5 grid size-5 place-items-center rounded-full shadow">
          <Check className="size-3" />
        </span>
      ) : null}
    </button>
  );
}
