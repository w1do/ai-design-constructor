"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { ru } from "@/shared/config/ru";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { UiKitComponents } from "./UiKitComponents";
import { UiKitTokens } from "./UiKitTokens";

export function UiKitView() {
  const spec = useSpecStore((state) => state.spec);
  const u = ru.pages.uiKit;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-fluid-title font-semibold">{u.title}</h1>
          <p className="text-muted mt-1.5 max-w-2xl text-sm leading-relaxed">{u.description}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="secondary">
            <Link href="/templates">{u.openTemplates}</Link>
          </Button>
          <Button asChild>
            <Link href="/">
              {u.openStudio}
              <ArrowRight className="size-4" />
            </Link>
          </Button>
        </div>
      </div>
      <section className="surface-card p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-muted text-[11px] font-medium tracking-wide uppercase">
            {u.currentSystem}
          </span>
          <h2 className="text-base font-semibold">{spec.meta.name}</h2>
          <Badge variant="primary">v{spec.meta.version}</Badge>
          {spec.meta.tags.slice(0, 4).map((tag) => (
            <Badge key={tag}>{tag}</Badge>
          ))}
        </div>
        <p className="text-muted mt-2 max-w-2xl text-sm leading-relaxed">{spec.meta.description}</p>
      </section>
      <UiKitTokens spec={spec} />
      <UiKitComponents spec={spec} />
    </div>
  );
}
