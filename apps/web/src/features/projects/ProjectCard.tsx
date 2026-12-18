import { Layers } from "lucide-react";
import Link from "next/link";
import type { Project } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { formatDateTime } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/badge";
import { Card } from "@/shared/ui/card";

const statuses: Record<
  Project["status"],
  { label: string; variant: "default" | "warning" | "success" | "danger" }
> = {
  draft: { label: ru.pages.projects.statusDraft, variant: "default" },
  generating: { label: ru.pages.projects.statusGenerating, variant: "warning" },
  ready: { label: ru.pages.projects.statusReady, variant: "success" },
  error: { label: ru.pages.projects.statusError, variant: "danger" },
};

interface ProjectCardProps {
  project: Project;
  presetName: string | null;
}

export function ProjectCard({ project, presetName }: ProjectCardProps) {
  const status = statuses[project.status];
  return (
    <Link
      href={`/projects/${project.id}`}
      className="group focus-visible:ring-ring focus-visible:ring-offset-background block h-full rounded-2xl focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none"
    >
      <Card className="group-hover:border-primary/50 flex h-full flex-col gap-3 p-4 transition-colors">
        <div className="flex items-start gap-3">
          <span className="bg-primary/15 grid size-9 shrink-0 place-items-center rounded-xl text-[color:var(--accent-text)]">
            <Layers className="size-[18px]" />
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-sm font-semibold">{project.name}</h2>
            <p className="text-muted mt-0.5 line-clamp-2 text-xs leading-relaxed">
              {project.description || project.name}
            </p>
          </div>
          <Badge variant={status.variant} className="shrink-0">
            {status.label}
          </Badge>
        </div>
        <div className="text-muted mt-auto flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px]">
          <span>
            {ru.pages.projects.preset}: {presetName ?? project.presetId}
          </span>
          <span>
            {ru.pages.projects.updated}: {formatDateTime(project.updatedAt)}
          </span>
        </div>
      </Card>
    </Link>
  );
}
