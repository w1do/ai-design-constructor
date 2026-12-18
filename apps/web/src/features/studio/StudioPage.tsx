"use client";

import { PreviewPanel } from "@/features/preview/PreviewPanel";
import { SidePanel } from "@/features/export-panel/SidePanel";
import { StudioLeftColumn } from "./StudioLeftColumn";

export function StudioPage() {
  return (
    <div
      id="studio"
      className="grid grid-cols-1 gap-4 xl:grid-cols-[340px_minmax(0,1fr)] 2xl:grid-cols-[360px_minmax(0,1fr)_300px]"
    >
      <StudioLeftColumn />
      <PreviewPanel />
      <div className="xl:col-span-2 2xl:col-span-1">
        <SidePanel />
      </div>
    </div>
  );
}
