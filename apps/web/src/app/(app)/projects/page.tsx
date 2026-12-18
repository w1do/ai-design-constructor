import type { Metadata } from "next";
import { ProjectsView } from "@/features/projects/ProjectsView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.pages.projects.title,
  description: ru.pages.projects.description,
};

export default function ProjectsPage() {
  return <ProjectsView />;
}
