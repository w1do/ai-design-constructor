"use client";

import { useMemo, useState } from "react";
import { usePresets } from "@/shared/api/hooks/useProjects";
import type { Preset } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { parseDesignSystemSpec } from "@/shared/spec/schema";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";
import { toast } from "@/shared/ui/toast";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { useStudioStore } from "@/features/studio/useStudioStore";
import { filterPresets } from "./presetFilter";
import { PresetCard } from "./PresetCard";
import { TemplateFilters } from "./TemplateFilters";

interface PresetGalleryProps {
  mode?: "studio" | "templates";
  limit?: number;
}

export function PresetGallery({ mode = "studio", limit }: PresetGalleryProps) {
  const presetsQuery = usePresets();
  const selectedPresetId = useStudioStore((state) => state.selectedPresetId);
  const studioTags = useStudioStore((state) => state.selectedTags);
  const setSelectedPreset = useStudioStore((state) => state.setSelectedPreset);
  const replaceSpec = useSpecStore((state) => state.replaceSpec);
  const [query, setQuery] = useState("");
  const [localTags, setLocalTags] = useState<string[]>([]);
  const presets = useMemo(() => presetsQuery.data ?? [], [presetsQuery.data]);
  const allTags = useMemo(
    () =>
      Array.from(new Set(presets.flatMap((preset) => preset.tags))).sort((a, b) =>
        a.localeCompare(b, "ru"),
      ),
    [presets],
  );
  const activeTags = mode === "studio" ? studioTags : localTags;
  const filtered = useMemo(() => {
    const list = filterPresets(presets, {
      query: mode === "templates" ? query : "",
      tags: activeTags,
    });
    return limit ? list.slice(0, limit) : list;
  }, [presets, activeTags, mode, query, limit]);

  const handleSelect = (preset: Preset) => {
    const spec = parseDesignSystemSpec(preset.spec);
    if (!spec) {
      toast({ title: ru.studio.errors.presets, variant: "error" });
      return;
    }
    replaceSpec(spec);
    setSelectedPreset(preset.id);
    if (mode === "templates") {
      toast({
        title: ru.pages.templates.applied,
        description: preset.name,
        variant: "success",
        durationMs: 2500,
      });
    }
  };

  if (presetsQuery.isLoading) {
    return (
      <div
        className={cn(
          "grid gap-2.5",
          mode === "studio" ? "grid-cols-2" : "grid-cols-2 sm:grid-cols-3 xl:grid-cols-4",
        )}
      >
        {Array.from({ length: 6 }).map((_, index) => (
          <Skeleton key={index} className="h-[82px] w-full" />
        ))}
      </div>
    );
  }

  if (presetsQuery.isError) {
    return (
      <div
        role="alert"
        className="border-danger/40 bg-danger/10 text-danger rounded-xl border p-3 text-xs"
      >
        <p>{ru.studio.errors.presets}</p>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          className="mt-2"
          onClick={() => void presetsQuery.refetch()}
        >
          {ru.states.retry}
        </Button>
      </div>
    );
  }

  const resetTemplateFilters = () => {
    setQuery("");
    setLocalTags([]);
  };

  return (
    <div className="space-y-2.5">
      {mode === "templates" ? (
        <TemplateFilters
          allTags={allTags}
          query={query}
          selectedTags={localTags}
          onQueryChange={setQuery}
          onToggleTag={(tag) =>
            setLocalTags((current) =>
              current.includes(tag) ? current.filter((item) => item !== tag) : [...current, tag],
            )
          }
          onReset={resetTemplateFilters}
        />
      ) : null}
      {mode === "templates" ? (
        <p className="text-muted text-xs">{ru.pages.templates.count(filtered.length)}</p>
      ) : null}
      {filtered.length === 0 ? (
        <p className="border-border bg-surface/50 text-muted rounded-xl border px-3 py-4 text-xs leading-relaxed">
          {mode === "templates" ? ru.pages.templates.empty : ru.studio.presets.empty}
        </p>
      ) : (
        <div
          className={cn(
            "grid gap-2.5",
            mode === "studio" ? "grid-cols-2" : "grid-cols-2 sm:grid-cols-3 xl:grid-cols-4",
          )}
        >
          {filtered.map((preset) => (
            <PresetCard
              key={preset.id}
              preset={preset}
              selected={preset.id === selectedPresetId}
              onSelect={handleSelect}
            />
          ))}
        </div>
      )}
    </div>
  );
}
