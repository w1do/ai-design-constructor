"use client";

import { Search } from "lucide-react";
import { useState } from "react";
import { usePresets, useProjects } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { NewProjectDialog } from "@/features/app-shell/NewProjectDialog";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Skeleton } from "@/shared/ui/skeleton";
import { ProjectCard } from "./ProjectCard";

export function ProjectsView() {
  const { activeWorkspaceId } = useActiveWorkspace();
  const projectsQuery = useProjects(activeWorkspaceId);
  const presetsQuery = usePresets();
  const [query, setQuery] = useState("");
  const p = ru.pages.projects;
  const projects = projectsQuery.data ?? [];
  const presetNames = new Map((presetsQuery.data ?? []).map((preset) => [preset.id, preset.name]));
  const normalizedQuery = query.trim().toLowerCase();
  const filtered = normalizedQuery
    ? projects.filter((project) => project.name.toLowerCase().includes(normalizedQuery))
    : projects;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-fluid-title font-semibold">{p.title}</h1>
          <p className="text-muted mt-1.5 max-w-2xl text-sm leading-relaxed">{p.description}</p>
        </div>
        <NewProjectDialog />
      </div>
      <div className="relative max-w-sm">
        <Search className="text-muted pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2" />
        <Input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={p.searchPlaceholder}
          aria-label={p.searchLabel}
          className="pl-9"
        />
      </div>
      {projectsQuery.isLoading ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <Skeleton key={index} className="h-32 w-full" />
          ))}
        </div>
      ) : null}
      {projectsQuery.isError ? (
        <div role="alert" className="surface-card text-danger p-5 text-sm">
          <p>{ru.states.error}</p>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="mt-3"
            onClick={() => void projectsQuery.refetch()}
          >
            {ru.states.retry}
          </Button>
        </div>
      ) : null}
      {!projectsQuery.isLoading && !projectsQuery.isError && filtered.length === 0 ? (
        <div className="surface-card p-8 text-center">
          <p className="text-sm font-medium">{p.emptyTitle}</p>
          <p className="text-muted mx-auto mt-1.5 max-w-md text-sm">{p.emptyText}</p>
          {projects.length === 0 ? (
            <div className="mt-4 flex justify-center">
              <NewProjectDialog />
            </div>
          ) : null}
        </div>
      ) : null}
      {filtered.length > 0 ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((project) => (
            <ProjectCard
              key={project.id}
              project={project}
              presetName={presetNames.get(project.presetId) ?? null}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}
