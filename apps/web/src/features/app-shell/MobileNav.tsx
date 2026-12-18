"use client";

import { Menu as MenuIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { mainNav } from "@/shared/config/navigation";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { initials } from "@/shared/lib/format";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/shared/ui/dialog";
import { toast } from "@/shared/ui/toast";
import { isNavActive } from "./SideRail";

const bottomItems = mainNav.slice(0, 4);

export function MobileNav() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const { workspace, workspaces, switchWorkspace } = useActiveWorkspace();
  return (
    <div className="lg:hidden">
      <nav
        aria-label="Нижняя навигация"
        className="border-border bg-background/95 fixed inset-x-0 bottom-0 z-40 border-t pb-[env(safe-area-inset-bottom)] backdrop-blur-xl"
      >
        <ul className="mx-auto grid max-w-xl grid-cols-5">
          {bottomItems.map((item) => {
            const Icon = item.icon;
            const active = isNavActive(pathname, item.href, item.exact);
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "focus-visible:ring-ring flex flex-col items-center gap-1 px-1 py-2.5 text-xs font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none",
                    active ? "text-[color:var(--accent-text)]" : "text-muted hover:text-foreground",
                  )}
                >
                  <Icon className="size-5" />
                  <span className="truncate">{item.label}</span>
                </Link>
              </li>
            );
          })}
          <li>
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <button
                  type="button"
                  className="text-muted hover:text-foreground focus-visible:ring-ring flex w-full flex-col items-center gap-1 px-1 py-2.5 text-xs font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none"
                >
                  <MenuIcon className="size-5" />
                  <span>{ru.nav.menu}</span>
                </button>
              </DialogTrigger>
              <DialogContent className="top-auto bottom-4 max-h-[80dvh] translate-y-0 overflow-y-auto">
                <DialogTitle>{ru.nav.menu}</DialogTitle>
                <DialogDescription>
                  {ru.profile.workspaceLabel}: {workspace?.name ?? "—"}
                </DialogDescription>
                <nav aria-label="Основная навигация" className="mt-4 grid gap-1">
                  {mainNav.map((item) => {
                    const Icon = item.icon;
                    const active = isNavActive(pathname, item.href, item.exact);
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={() => setOpen(false)}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "focus-visible:ring-ring flex items-center gap-3 rounded-xl px-3 py-3 text-base font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none",
                          active
                            ? "bg-primary/15 text-foreground"
                            : "text-muted hover:bg-surface-raised hover:text-foreground",
                        )}
                      >
                        <Icon className="size-5" />
                        {item.label}
                      </Link>
                    );
                  })}
                </nav>
                <div className="border-border mt-4 border-t pt-3">
                  <p className="text-muted px-2 text-xs font-medium tracking-wide uppercase">
                    {ru.profile.workspaceLabel}
                  </p>
                  <div className="mt-2 grid gap-1">
                    {workspaces.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => {
                          if (item.id !== workspace?.id) {
                            switchWorkspace(item.id);
                            toast({
                              title: ru.profile.workspaceSwitched,
                              variant: "info",
                              durationMs: 2500,
                            });
                          }
                          setOpen(false);
                        }}
                        aria-current={item.id === workspace?.id ? "true" : undefined}
                        className="hover:bg-surface-raised focus-visible:ring-ring flex items-center gap-3 rounded-xl px-2 py-2.5 text-left transition-colors focus-visible:ring-2 focus-visible:outline-none"
                      >
                        <span className="bg-surface-raised grid size-8 shrink-0 place-items-center rounded-lg text-xs font-medium">
                          {initials(item.name)}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm">{item.name}</span>
                          <span className="text-muted block truncate text-xs">
                            {item.role ? ru.roles[item.role] : ""}
                          </span>
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              </DialogContent>
            </Dialog>
          </li>
        </ul>
      </nav>
    </div>
  );
}
