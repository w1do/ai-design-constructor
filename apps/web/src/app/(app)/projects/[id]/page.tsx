import type { Metadata } from "next";
import { ProjectDetailView } from "@/features/projects/ProjectDetailView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: "Проект",
  description: ru.pages.projectDetail.specDescription,
};

export default async function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ProjectDetailView projectId={id} />;
}
