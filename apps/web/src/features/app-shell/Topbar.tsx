"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { ru } from "@/shared/config/ru";
import { useUiStore } from "@/shared/store/uiStore";
import { Badge } from "@/shared/ui/badge";
import { HelpDialog } from "./HelpDialog";
import { NewProjectDialog } from "./NewProjectDialog";
import { ProfileMenu } from "./ProfileMenu";
import { ThemeToggle } from "./ThemeToggle";

export function Topbar() {
  const openPalette = useUiStore((state) => state.openPalette);
  return (
    <header className="border-border/50 bg-background/80 sticky top-0 z-40 h-[72px] border-b backdrop-blur-xl">
      <div className="mx-auto flex h-[72px] w-full max-w-[1760px] items-center gap-3 px-3 sm:px-4 lg:px-5">
        <Link
          href="/"
          className="focus-visible:ring-ring flex shrink-0 items-center gap-2 rounded-lg focus-visible:ring-2 focus-visible:outline-none"
        >
          <img src="/logo-ui-forge.svg" alt="" width={30} height={30} className="size-[30px]" />
          <span className="text-lg font-semibold tracking-tight">{ru.appName}</span>
          <Badge variant="primary" className="px-1.5 py-0 text-[10px]">
            {ru.beta}
          </Badge>
        </Link>
        <button
          type="button"
          onClick={openPalette}
          aria-label={ru.topbar.searchLabel}
          className="border-border bg-surface text-muted hover:border-primary/40 hover:text-foreground focus-visible:ring-ring ml-3 hidden h-10 w-full max-w-[320px] items-center gap-2.5 rounded-xl border px-3 text-sm transition-colors focus-visible:ring-2 focus-visible:outline-none md:flex"
        >
          <Search className="size-4 shrink-0" />
          <span className="flex-1 truncate text-left">{ru.topbar.searchPlaceholder}</span>
          <kbd className="border-border rounded-md border px-1.5 py-0.5 text-[11px]">⌘K</kbd>
        </button>
        <div className="ml-auto flex items-center gap-1 sm:gap-1.5">
          <button
            type="button"
            onClick={openPalette}
            aria-label={ru.commandPalette.open}
            className="text-muted hover:bg-surface-raised hover:text-foreground focus-visible:ring-ring grid size-10 place-items-center rounded-xl transition-colors focus-visible:ring-2 focus-visible:outline-none md:hidden"
          >
            <Search className="size-5" />
          </button>
          <HelpDialog />
          <ThemeToggle />
          <NewProjectDialog />
          <div className="lg:hidden">
            <ProfileMenu compact />
          </div>
        </div>
      </div>
    </header>
  );
}
