"use client";

import type { ReactNode } from "react";
import { CommandPalette } from "@/features/command-palette/CommandPalette";
import { ru } from "@/shared/config/ru";
import { MobileNav } from "./MobileNav";
import { SideRail } from "./SideRail";
import { Topbar } from "./Topbar";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh">
      <a
        href="#main"
        className="focus:bg-primary focus:text-primary-foreground sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[100] focus:rounded-lg focus:px-3 focus:py-2 focus:text-sm"
      >
        {ru.actions.skipToContent}
      </a>
      <Topbar />
      <div className="mx-auto flex w-full max-w-[1760px] gap-4 px-3 sm:px-4 lg:px-5">
        <SideRail />
        <main id="main" className="min-w-0 flex-1 py-4 pb-24 lg:pb-4">
          {children}
        </main>
      </div>
      <MobileNav />
      <CommandPalette />
    </div>
  );
}
