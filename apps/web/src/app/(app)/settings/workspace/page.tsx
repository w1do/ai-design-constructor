import type { Metadata } from "next";
import { WorkspaceView } from "@/features/workspace/WorkspaceView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.workspace.workspacePage.title,
  description: ru.workspace.workspacePage.description,
};

export default function WorkspaceSettingsPage() {
  return <WorkspaceView />;
}
