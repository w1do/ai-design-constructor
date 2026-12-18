import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { GenerationProgress } from "@/features/generation-progress/GenerationProgress";
import { PresetGallery } from "@/features/preset-gallery/PresetGallery";
import { PromptComposer } from "@/features/prompt-composer/PromptComposer";
import { ReferenceDropzone } from "@/features/references-uploader/ReferenceDropzone";
import { ru } from "@/shared/config/ru";

export function StudioLeftColumn() {
  return (
    <div className="surface-card flex min-w-0 flex-col gap-3.5 p-4">
      <PromptComposer />
      <ReferenceDropzone />
      <div>
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-medium">{ru.studio.presets.title}</h2>
          <Link
            href="/templates"
            className="focus-visible:ring-ring inline-flex items-center gap-1 rounded text-xs font-medium text-[color:var(--accent-text)] hover:underline focus-visible:ring-2 focus-visible:outline-none"
          >
            {ru.studio.presets.all}
            <ArrowRight className="size-3.5" />
          </Link>
        </div>
        <div className="mt-2">
          <PresetGallery mode="studio" limit={6} />
        </div>
      </div>
      <GenerationProgress />
    </div>
  );
}
