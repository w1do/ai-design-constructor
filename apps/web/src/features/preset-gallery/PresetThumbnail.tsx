import { useMemo } from "react";
import type { Preset } from "@/shared/api/types";
import { parseDesignSystemSpec } from "@/shared/spec/schema";

export function PresetThumbnail({ preset }: { preset: Preset }) {
  const colors = useMemo(() => {
    const spec = parseDesignSystemSpec(preset.spec);
    return spec?.tokens.colors ?? null;
  }, [preset.spec]);
  if (!colors) {
    return <div aria-hidden="true" className="bg-surface-raised h-[70px] w-full rounded-xl" />;
  }
  return (
    <div
      aria-hidden="true"
      className="relative h-[70px] w-full overflow-hidden"
      style={{ backgroundColor: colors.background, color: colors.text }}
    >
      <div className="absolute inset-x-2 top-2 flex items-center gap-1">
        <span className="size-2 rounded-full" style={{ backgroundColor: colors.primary }} />
        <span
          className="h-1 w-5 rounded-full opacity-40"
          style={{ backgroundColor: colors.text }}
        />
        <span className="ml-auto flex items-center gap-1">
          <span
            className="h-1 w-3 rounded-full opacity-25"
            style={{ backgroundColor: colors.text }}
          />
          <span
            className="h-1 w-3 rounded-full opacity-25"
            style={{ backgroundColor: colors.text }}
          />
          <span
            className="h-2 w-6 rounded-full opacity-90"
            style={{ backgroundColor: colors.primary }}
          />
        </span>
      </div>
      <div className="absolute top-7 left-2.5 w-[50%] space-y-1.5">
        <div className="h-1.5 w-[88%] rounded-full" style={{ backgroundColor: colors.text }} />
        <div className="h-1.5 w-[66%] rounded-full" style={{ backgroundColor: colors.text }} />
        <div
          className="h-1 w-[74%] rounded-full opacity-50"
          style={{ backgroundColor: colors.textMuted }}
        />
        <div className="mt-2 h-3 w-12 rounded-full" style={{ backgroundColor: colors.primary }} />
      </div>
      <div
        className="absolute top-7 right-2 bottom-2.5 w-[36%] overflow-hidden rounded-lg"
        style={{
          background: `radial-gradient(circle at 30% 25%, ${colors.primary}, ${colors.surface} 72%)`,
        }}
      >
        <div
          className="absolute right-1 bottom-1 h-4 w-9 rounded border opacity-80"
          style={{ backgroundColor: colors.surface, borderColor: colors.border }}
        />
      </div>
    </div>
  );
}
