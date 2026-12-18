import type { Metadata } from "next";
import { UiKitView } from "@/features/ui-kit/UiKitView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.pages.uiKit.title,
  description: ru.pages.uiKit.description,
};

export default function UiKitPage() {
  return <UiKitView />;
}
