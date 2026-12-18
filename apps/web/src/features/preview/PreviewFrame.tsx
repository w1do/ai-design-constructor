"use client";

import { useMemo } from "react";
import { useSpecStore } from "@/features/spec-editor/useSpecStore";
import { ru } from "@/shared/config/ru";
import {
  buildComponentsDocument,
  buildDemoDocument,
  buildUnavailableDocument,
} from "./demo/buildDemoDocument";
import { collectInterFontFaces } from "./demo/demoFontFaces";

export function PreviewFrame({ mode = "page" }: { mode?: "page" | "components" }) {
  const spec = useSpecStore((state) => state.spec);
  const document = useMemo(() => {
    const fontFaces = collectInterFontFaces();
    const html =
      mode === "components"
        ? buildComponentsDocument(spec, fontFaces)
        : buildDemoDocument(spec, fontFaces);
    return html || buildUnavailableDocument();
  }, [mode, spec]);
  return (
    <iframe
      title={
        mode === "components"
          ? ru.studio.preview.demoFrameTitle
          : ru.studio.preview.frameTitle
      }
      srcDoc={document}
      sandbox="allow-same-origin"
      className="size-full border-0 bg-black"
    />
  );
}
