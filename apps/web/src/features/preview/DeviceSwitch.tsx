"use client";

import { Monitor, Smartphone, Tablet, type LucideIcon } from "lucide-react";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";

export type PreviewDevice = "desktop" | "tablet" | "mobile";

const devices: Array<{ id: PreviewDevice; label: string; icon: LucideIcon }> = [
  { id: "desktop", label: ru.studio.preview.deviceDesktop, icon: Monitor },
  { id: "tablet", label: ru.studio.preview.deviceTablet, icon: Tablet },
  { id: "mobile", label: ru.studio.preview.deviceMobile, icon: Smartphone },
];

interface DeviceSwitchProps {
  device: PreviewDevice;
  onChange: (device: PreviewDevice) => void;
}

export function DeviceSwitch({ device, onChange }: DeviceSwitchProps) {
  return (
    <div
      role="group"
      aria-label={ru.studio.preview.deviceLabel}
      className="border-border bg-surface flex shrink-0 items-center gap-1 rounded-xl border p-1"
    >
      {devices.map((item) => {
        const Icon = item.icon;
        return (
          <button
            key={item.id}
            type="button"
            aria-label={item.label}
            aria-pressed={device === item.id}
            title={item.label}
            onClick={() => onChange(item.id)}
            className={cn(
              "focus-visible:ring-ring grid size-8 place-items-center rounded-lg transition-colors focus-visible:ring-2 focus-visible:outline-none",
              device === item.id
                ? "bg-primary/15 text-[color:var(--accent-text)]"
                : "text-muted hover:bg-surface-raised hover:text-foreground",
            )}
          >
            <Icon className="size-4" />
          </button>
        );
      })}
    </div>
  );
}
