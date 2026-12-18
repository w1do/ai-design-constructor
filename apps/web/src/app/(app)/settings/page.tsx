import type { Metadata } from "next";
import { SettingsView } from "@/features/settings-panel/SettingsView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.workspace.settingsPage.title,
  description: ru.workspace.settingsPage.description,
};

export default function SettingsPage() {
  return <SettingsView />;
}
