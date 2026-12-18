"use client";

import { Download, Settings } from "lucide-react";
import dynamic from "next/dynamic";
import { ru } from "@/shared/config/ru";
import { Skeleton } from "@/shared/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/shared/ui/tabs";
import { ExportPanel } from "./ExportPanel";

const SideSettingsPanel = dynamic(
  () => import("./SideSettingsPanel").then((mod) => mod.SideSettingsPanel),
  { ssr: false, loading: () => <Skeleton className="h-64 w-full" /> },
);

const tabClass =
  "justify-center rounded-lg py-2 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground";

export function SidePanel() {
  const s = ru.studio.side;
  return (
    <section
      aria-label={s.tabsLabel}
      className="border-border bg-card rounded-2xl border p-3 sm:p-4"
    >
      <Tabs defaultValue="export" className="flex flex-col gap-4">
        <TabsList className="border-border bg-surface grid w-full grid-cols-2 gap-1 rounded-xl border p-1">
          <TabsTrigger value="export" className={tabClass}>
            <Download className="size-4" />
            {s.export}
          </TabsTrigger>
          <TabsTrigger value="settings" className={tabClass}>
            <Settings className="size-4" />
            {s.settings}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="export" className="mt-0">
          <ExportPanel />
        </TabsContent>
        <TabsContent value="settings" className="mt-0">
          <SideSettingsPanel />
        </TabsContent>
      </Tabs>
    </section>
  );
}
