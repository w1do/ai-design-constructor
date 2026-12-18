"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { ru } from "@/shared/config/ru";
import { PresetGallery } from "@/features/preset-gallery/PresetGallery";
import { Button } from "@/shared/ui/button";

export function TemplatesView() {
  const t = ru.pages.templates;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-fluid-title font-semibold">{t.title}</h1>
          <p className="text-muted mt-1.5 max-w-2xl text-sm leading-relaxed">{t.description}</p>
        </div>
        <Button asChild variant="secondary">
          <Link href="/">
            {t.openStudio}
            <ArrowRight className="size-4" />
          </Link>
        </Button>
      </div>
      <PresetGallery mode="templates" />
    </div>
  );
}
