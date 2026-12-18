"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { ru } from "@/shared/config/ru";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { ThemeToggle } from "./ThemeToggle";

export function PublicHeader() {
  return (
    <header className="border-border/50 bg-background/85 sticky top-0 z-40 h-[72px] border-b backdrop-blur-xl">
      <div className="mx-auto flex h-[72px] w-full max-w-6xl items-center gap-3 px-4 sm:px-6">
        <Link
          href="/"
          className="focus-visible:ring-ring flex shrink-0 items-center gap-2 rounded-lg focus-visible:ring-2 focus-visible:outline-none"
        >
          <img src="/logo-ui-forge.svg" alt="" width={30} height={30} className="size-[30px]" />
          <span className="text-lg font-semibold tracking-tight">{ru.appName}</span>
          <Badge variant="primary" className="hidden px-1.5 py-0 text-[10px] sm:inline-flex">
            {ru.beta}
          </Badge>
        </Link>
        <nav
          aria-label="Навигация публичных страниц"
          className="ml-auto flex items-center gap-1 sm:gap-2"
        >
          <Link
            href="/pricing"
            className="text-muted hover:text-foreground focus-visible:ring-ring hidden rounded-lg px-2.5 py-2 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none md:inline-flex"
          >
            {ru.pages.pricing.title}
          </Link>
          <Link
            href="/login"
            className="text-muted hover:text-foreground focus-visible:ring-ring hidden rounded-lg px-2.5 py-2 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none md:inline-flex"
          >
            {ru.profile.login}
          </Link>
          <ThemeToggle />
          <Button asChild className="ml-1 hidden sm:inline-flex">
            <Link href="/">
              {ru.openStudio}
              <ArrowRight className="size-4" />
            </Link>
          </Button>
          <Button asChild className="ml-1 sm:hidden">
            <Link href="/login">{ru.profile.login}</Link>
          </Button>
        </nav>
      </div>
    </header>
  );
}
