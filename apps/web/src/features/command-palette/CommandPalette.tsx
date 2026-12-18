"use client";

import { FolderKanban, Search, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, type KeyboardEvent } from "react";
import { useProjects } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { mainNav } from "@/shared/config/navigation";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { useUiStore } from "@/shared/store/uiStore";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/shared/ui/dialog";

interface PaletteEntry {
  id: string;
  label: string;
  hint: string;
  href: string;
  Icon: LucideIcon;
}

export function CommandPalette() {
  const paletteOpen = useUiStore((state) => state.paletteOpen);
  const closePalette = useUiStore((state) => state.closePalette);
  const togglePalette = useUiStore((state) => state.togglePalette);
  const router = useRouter();
  const { activeWorkspaceId } = useActiveWorkspace();
  const projectsQuery = useProjects(activeWorkspaceId);
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    const handleKeyDown = (event: globalThis.KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        togglePalette();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [togglePalette]);

  const entries = useMemo<PaletteEntry[]>(() => {
    const pages = mainNav.map((item) => ({
      id: `nav-${item.href.replaceAll("/", "-")}`,
      label: item.label,
      hint: ru.commandPalette.pagesSection,
      href: item.href,
      Icon: item.icon,
    }));
    const projects = (projectsQuery.data ?? []).map((project) => ({
      id: `project-${project.id}`,
      label: project.name,
      hint: ru.commandPalette.projectsSection,
      href: `/projects/${project.id}`,
      Icon: FolderKanban,
    }));
    return [...projects, ...pages];
  }, [projectsQuery.data]);

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) {
      return entries;
    }
    return entries.filter(
      (entry) =>
        entry.label.toLowerCase().includes(normalized) ||
        entry.hint.toLowerCase().includes(normalized),
    );
  }, [entries, query]);

  const active = filtered.length > 0 ? Math.min(activeIndex, filtered.length - 1) : 0;

  const reset = () => {
    setQuery("");
    setActiveIndex(0);
  };

  const select = (entry: PaletteEntry) => {
    reset();
    closePalette();
    router.push(entry.href);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex(filtered.length > 0 ? (active + 1) % filtered.length : 0);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex(filtered.length > 0 ? (active - 1 + filtered.length) % filtered.length : 0);
    } else if (event.key === "Enter") {
      event.preventDefault();
      const entry = filtered[active];
      if (entry) {
        select(entry);
      }
    }
  };

  return (
    <Dialog
      open={paletteOpen}
      onOpenChange={(next) => {
        if (!next) {
          reset();
          closePalette();
        }
      }}
    >
      <DialogContent className="max-w-xl p-0">
        <DialogTitle className="sr-only">{ru.commandPalette.title}</DialogTitle>
        <DialogDescription className="sr-only">{ru.commandPalette.description}</DialogDescription>
        <div className="border-border flex items-center gap-2.5 border-b px-4 py-3.5 pr-12">
          <Search className="text-muted size-4 shrink-0" />
          <input
            role="combobox"
            aria-expanded="true"
            aria-controls="command-palette-list"
            aria-activedescendant={filtered[active] ? `command-${filtered[active].id}` : undefined}
            aria-autocomplete="list"
            aria-label={ru.commandPalette.placeholder}
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActiveIndex(0);
            }}
            onKeyDown={handleKeyDown}
            placeholder={ru.commandPalette.placeholder}
            autoFocus
            className="text-foreground placeholder:text-muted w-full bg-transparent text-base focus-visible:outline-none"
          />
        </div>
        <div
          id="command-palette-list"
          role="listbox"
          aria-label={ru.commandPalette.title}
          className="max-h-80 overflow-y-auto p-2"
        >
          {filtered.length === 0 ? (
            <p className="text-muted px-3 py-6 text-center text-sm">{ru.commandPalette.empty}</p>
          ) : (
            filtered.map((entry, index) => {
              const Icon = entry.Icon;
              return (
                <button
                  key={entry.id}
                  id={`command-${entry.id}`}
                  type="button"
                  role="option"
                  aria-selected={index === active}
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => select(entry)}
                  className={cn(
                    "focus-visible:ring-ring flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition-colors focus-visible:ring-2 focus-visible:outline-none",
                    index === active
                      ? "bg-primary/15 text-foreground"
                      : "text-foreground hover:bg-surface-raised",
                  )}
                >
                  <Icon className="text-muted size-4 shrink-0" />
                  <span className="min-w-0 flex-1 truncate">{entry.label}</span>
                  <span className="text-muted text-xs">{entry.hint}</span>
                </button>
              );
            })
          )}
        </div>
        <div className="border-border text-muted border-t px-4 py-2.5 text-xs">
          {ru.commandPalette.hint}
        </div>
      </DialogContent>
    </Dialog>
  );
}
