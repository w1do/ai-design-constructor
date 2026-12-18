import type { Metadata } from "next";
import { TemplatesView } from "@/features/templates/TemplatesView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.pages.templates.title,
  description: ru.pages.templates.description,
};

export default function TemplatesPage() {
  return <TemplatesView />;
}
