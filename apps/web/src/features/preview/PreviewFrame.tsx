"use client";

import { useMemo } from "react";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { ru } from "@/shared/config/ru";
import { buildDemoDocument, buildUnavailableDocument } from "./demo/buildDemoDocument";
import { collectInterFontFaces } from "./demo/demoFontFaces";

export function PreviewFrame() {
  const spec = useSpecStore((state) => state.spec);
  const document = useMemo(() => {
    const html = buildDemoDocument(spec, collectInterFontFaces());
    return html || buildUnavailableDocument();
  }, [spec]);
  return (
    <iframe
      title={ru.studio.preview.frameTitle}
      srcDoc={document}
      sandbox="allow-same-origin"
      className="size-full border-0 bg-black"
    />
  );
}
