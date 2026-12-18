import type { Metadata } from "next";
import { AgentsView } from "@/features/agents/AgentsView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.pages.agents.title,
  description: ru.pages.agents.description,
};

export default function AgentsPage() {
  return <AgentsView />;
}
