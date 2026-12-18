"use client";

import { ArrowRight, Sparkles } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { mainNav } from "@/shared/config/navigation";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { Button } from "@/shared/ui/button";
import { ProfileMenu } from "./ProfileMenu";

export function isNavActive(pathname: string, href: string, exact?: boolean): boolean {
  if (exact) {
    return pathname === href;
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function SideRail() {
  const pathname = usePathname();
  return (
    <aside className="sticky top-[72px] hidden h-[calc(100dvh-72px)] w-[176px] shrink-0 flex-col gap-3 py-4 lg:flex">
      <nav aria-label="Основная навигация" className="flex flex-col gap-1">
        {mainNav.map((item) => {
          const Icon = item.icon;
          const active = isNavActive(pathname, item.href, item.exact);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "focus-visible:ring-ring flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none",
                active
                  ? "bg-primary/15 text-foreground"
                  : "text-muted hover:bg-surface-raised hover:text-foreground",
              )}
            >
              <Icon
                className={cn("size-[18px] shrink-0", active && "text-[color:var(--accent-text)]")}
              />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="mt-auto space-y-2">
        <div className="promo-card border-border relative overflow-hidden rounded-2xl border p-4">
          <span className="bg-primary/20 grid size-9 place-items-center rounded-xl text-[color:var(--accent-text)]">
            <Sparkles className="size-[18px]" />
          </span>
          <p className="mt-3 text-sm leading-snug font-semibold">{ru.rail.promoTitle}</p>
          <p className="text-muted mt-1.5 text-xs leading-relaxed">{ru.rail.promoText}</p>
          <Button asChild size="sm" className="mt-3 w-full">
            <Link href="/#studio">
              {ru.rail.promoAction}
              <ArrowRight className="size-3.5" />
            </Link>
          </Button>
        </div>
        <ProfileMenu />
      </div>
    </aside>
  );
}
