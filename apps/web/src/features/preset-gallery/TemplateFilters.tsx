"use client";

import { Search } from "lucide-react";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";

interface TemplateFiltersProps {
  allTags: string[];
  query: string;
  selectedTags: string[];
  onQueryChange: (query: string) => void;
  onToggleTag: (tag: string) => void;
  onReset: () => void;
}

export function TemplateFilters({
  allTags,
  query,
  selectedTags,
  onQueryChange,
  onToggleTag,
  onReset,
}: TemplateFiltersProps) {
  const t = ru.pages.templates;
  const chipClass = (active: boolean) =>
    cn(
      "focus-visible:ring-ring rounded-full border px-3 py-1 text-xs font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none",
      active
        ? "border-primary/60 bg-primary/20 text-foreground"
        : "border-border bg-surface text-muted hover:border-primary/40 hover:text-foreground",
    );
  const hasFilters = query.trim().length > 0 || selectedTags.length > 0;
  return (
    <div className="flex flex-col gap-3">
      <div className="relative max-w-sm">
        <Search className="text-muted pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2" />
        <Input
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder={t.searchPlaceholder}
          aria-label={t.searchLabel}
          className="pl-9"
        />
      </div>
      <div
        role="group"
        aria-label={t.tagFilterLabel}
        className="flex flex-wrap items-center gap-1.5"
      >
        <button
          type="button"
          aria-pressed={selectedTags.length === 0}
          onClick={() => selectedTags.forEach(onToggleTag)}
          className={chipClass(selectedTags.length === 0)}
        >
          {t.allTags}
        </button>
        {allTags.map((tag) => (
          <button
            key={tag}
            type="button"
            aria-pressed={selectedTags.includes(tag)}
            onClick={() => onToggleTag(tag)}
            className={chipClass(selectedTags.includes(tag))}
          >
            {tag}
          </button>
        ))}
      </div>
      {hasFilters ? (
        <div>
          <Button type="button" variant="ghost" size="sm" onClick={onReset}>
            {t.reset}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
