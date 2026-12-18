"use client";

import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { BrandingForm } from "@/features/settings-panel/BrandingForm";
import { LlmSettingsForm } from "@/features/settings-panel/LlmSettingsForm";

export function SideSettingsPanel() {
  const { activeWorkspaceId } = useActiveWorkspace();
  return (
    <div className="space-y-5">
      <LlmSettingsForm key={`llm-${activeWorkspaceId ?? "none"}`} compact />
      <BrandingForm key={`branding-${activeWorkspaceId ?? "none"}`} compact />
    </div>
  );
}
