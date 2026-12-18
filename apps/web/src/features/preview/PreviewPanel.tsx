"use client";

import { Braces, Eye, LayoutGrid, LayoutTemplate, Pencil } from "lucide-react";
import dynamic from "next/dynamic";
import { useState } from "react";
import { QualityReportPanel } from "@/features/export-panel/QualityReportPanel";
import { type PreviewTab, useStudioStore } from "@/features/studio/useStudioStore";
import { useGenerationHistory } from "@/shared/api/hooks/useProjects";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { toAssetsReport, toChecklistReport } from "@/shared/api/reports";
import { ru } from "@/shared/config/ru";
import { Skeleton } from "@/shared/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/ui/tabs";
import { DeviceSwitch, type PreviewDevice } from "./DeviceSwitch";
import { PreviewFrame } from "./PreviewFrame";

const panelSkeleton = () => <Skeleton className="h-72 w-full" />;

const SpecEditorPanel = dynamic(
  () => import("@/features/spec-editor/SpecEditorPanel").then((mod) => mod.SpecEditorPanel),
  { ssr: false, loading: panelSkeleton },
);

const ComponentsPanel = dynamic(
  () => import("@/features/spec-editor/ComponentsPanel").then((mod) => mod.ComponentsPanel),
  { ssr: false, loading: panelSkeleton },
);

const JsonSpecPanel = dynamic(
  () => import("@/features/spec-editor/JsonSpecPanel").then((mod) => mod.JsonSpecPanel),
  { ssr: false, loading: panelSkeleton },
);

const previewWidths: Record<PreviewDevice, string> = {
  desktop: "100%",
  tablet: "768px",
  mobile: "390px",
};

const tabClass =
  "relative rounded-none px-1.5 py-2.5 after:absolute after:inset-x-1 after:bottom-0 after:h-0.5 after:rounded-full after:bg-transparent data-[state=active]:text-foreground data-[state=active]:after:bg-primary sm:px-3";

const scrollAreaClass =
  "mt-0 max-h-[min(860px,calc(100dvh-190px))] min-h-[420px] overflow-y-auto pr-1";

export function PreviewPanel() {
  const [device, setDevice] = useState<PreviewDevice>("desktop");
  const { activeWorkspaceId } = useActiveWorkspace();
  const currentProjectId = useStudioStore((state) => state.currentProjectId);
  const previewTab = useStudioStore((state) => state.previewTab);
  const setPreviewTab = useStudioStore((state) => state.setPreviewTab);
  const historyQuery = useGenerationHistory(activeWorkspaceId, currentProjectId);
  const latestRun = historyQuery.data?.[0] ?? null;
  const checklistReport = toChecklistReport(latestRun?.checklist_report);
  const assetsReport = toAssetsReport(latestRun?.assets_report);
  const p = ru.studio.preview;
  return (
    <section
      aria-label={p.tabsLabel}
      className="border-border bg-card flex min-w-0 flex-col rounded-2xl border p-3 sm:p-4"
    >
      <Tabs
        value={previewTab}
        onValueChange={(value) => setPreviewTab(value as PreviewTab)}
        className="flex min-w-0 flex-col gap-4"
      >
        <div className="flex items-center justify-between gap-2">
          <TabsList className="border-border min-w-0 flex-1 scrollbar-thin overflow-x-auto border-b">
            <TabsTrigger value="preview" className={tabClass}>
              <Eye className="size-4" />
              {p.tabPreview}
            </TabsTrigger>
            <TabsTrigger value="editor" className={tabClass}>
              <Pencil className="size-4" />
              {p.tabEditor}
            </TabsTrigger>
            <TabsTrigger value="components" className={tabClass}>
              <LayoutGrid className="size-4" />
              {p.tabComponents}
            </TabsTrigger>
            <TabsTrigger value="design-system" className={tabClass}>
              <Braces className="size-4" />
              {p.tabDesignSystem}
            </TabsTrigger>
            <TabsTrigger value="demo" className={tabClass}>
              <LayoutTemplate className="size-4" />
              {p.tabDemo}
            </TabsTrigger>
          </TabsList>
          <DeviceSwitch device={device} onChange={setDevice} />
        </div>
        <TabsContent value="preview" className="mt-0 pt-2">
          <div className="preview-height border-border bg-surface-raised flex justify-center overflow-hidden rounded-2xl border sm:p-1.5">
            <div
              className="h-full w-full overflow-hidden rounded-xl shadow-[0_0_60px_var(--card-glow)] transition-[max-width] duration-300"
              style={{ maxWidth: previewWidths[device] }}
            >
              <PreviewFrame />
            </div>
          </div>
          <QualityReportPanel
            checklistReport={checklistReport}
            assetsReport={assetsReport}
          />
        </TabsContent>
        <TabsContent value="editor" className={scrollAreaClass}>
          <SpecEditorPanel />
        </TabsContent>
        <TabsContent value="components" className={scrollAreaClass}>
          <ComponentsPanel />
        </TabsContent>
        <TabsContent value="design-system" className={scrollAreaClass}>
          <JsonSpecPanel />
        </TabsContent>
        <TabsContent value="demo" className="mt-0 pt-2">
          <div className="preview-height border-border bg-surface-raised flex justify-center overflow-hidden rounded-2xl border sm:p-1.5">
            <div
              className="h-full w-full overflow-hidden rounded-xl shadow-[0_0_60px_var(--card-glow)] transition-[max-width] duration-300"
              style={{ maxWidth: previewWidths[device] }}
            >
              <PreviewFrame mode="components" />
            </div>
          </div>
          <QualityReportPanel
            checklistReport={checklistReport}
            assetsReport={assetsReport}
          />
        </TabsContent>
      </Tabs>
    </section>
  );
}
