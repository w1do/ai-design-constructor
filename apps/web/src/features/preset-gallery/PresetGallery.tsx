"use client";

import { useQueries } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { api } from "@/shared/api/endpoints";
import { usePresets } from "@/shared/api/hooks/useProjects";
import { queryKeys } from "@/shared/api/keys";
import type { PresetSummary } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { parseDesignSystemSpec, type DesignSystemSpec } from "@/shared/spec/schema";
import { presetOrder } from "@/shared/spec/presets";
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

function ordered(presets: PresetSummary[]): PresetSummary[] {
  const order = new Map(presetOrder.map((id, index) => [id, index]));
  return [...presets].sort((left, right) => {
    const leftIndex = order.get(left.id) ?? Number.MAX_SAFE_INTEGER;
    const rightIndex = order.get(right.id) ?? Number.MAX_SAFE_INTEGER;
    return leftIndex - rightIndex || left.name.localeCompare(right.name, "ru");
  });
}

export function PresetGallery({ mode = "studio", limit }: PresetGalleryProps) {
  const selectedPresetId = useStudioStore((state) => state.selectedPresetId);
  const studioTags = useStudioStore((state) => state.selectedTags);
  const setSelectedPreset = useStudioStore((state) => state.setSelectedPreset);
  const replaceSpec = useSpecStore((state) => state.replaceSpec);
  const [query, setQuery] = useState("");
  const [localTags, setLocalTags] = useState<string[]>([]);
  const allQuery = usePresets();
  const presetQuery = usePresets({
    search: mode === "templates" ? query.trim() || undefined : undefined,
    tags: mode === "studio" ? studioTags : localTags,
    match: "any",
  });
  const allPresets = useMemo(() => allQuery.data ?? [], [allQuery.data]);
  const filtered = useMemo(() => {
    const serverList = presetQuery.data ?? [];
    const list = mode === "studio" ? filterPresets(serverList, { tags: studioTags }) : serverList;
    const sorted = ordered(list);
    return limit ? sorted.slice(0, limit) : sorted;
  }, [presetQuery.data, studioTags, mode, limit]);
  const detailQueries = useQueries({
    queries: filtered.map((preset) => ({
      queryKey: queryKeys.preset(preset.id),
      queryFn: () => api.preset(preset.id),
      staleTime: 5 * 60_000,
      retry: false,
    })),
  });
  const specs = detailQueries.map((result) =>
    result.data ? parseDesignSystemSpec(result.data.content) : null,
  );
  const allTags = useMemo(
    () =>
      Array.from(new Set(allPresets.flatMap((preset) => preset.tags))).sort((a, b) =>
        a.localeCompare(b, "ru"),
      ),
    [allPresets],
  );

  const handleSelect = async (preset: PresetSummary, spec: DesignSystemSpec | null) => {
    let resolved = spec;
    if (!resolved) {
      try {
        const detail = await api.preset(preset.id);
        resolved = parseDesignSystemSpec(detail.content);
      } catch {
        resolved = null;
      }
    }
    if (!resolved) {
      toast({ title: ru.studio.errors.presets, variant: "error" });
      return;
    }
    replaceSpec(resolved);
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

  const isLoading = presetQuery.isLoading || allQuery.isLoading;
  const isError = presetQuery.isError || allQuery.isError;

  if (isLoading) {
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

  if (isError) {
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
          onClick={() => {
            void presetQuery.refetch();
            void allQuery.refetch();
          }}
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
          {filtered.map((preset, index) => (
            <PresetCard
              key={preset.id}
              preset={preset}
              spec={specs[index] ?? null}
              selected={preset.id === selectedPresetId}
              onSelect={() => void handleSelect(preset, specs[index] ?? null)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
