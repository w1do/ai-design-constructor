"use client";

import { create } from "zustand";
import { ru } from "@/shared/config/ru";

export type PreviewTab = "preview" | "editor" | "components" | "design-system" | "demo";

interface StudioState {
  prompt: string;
  selectedPresetId: string;
  selectedTags: string[];
  currentProjectId: string | null;
  activeRunId: string | null;
  previewTab: PreviewTab;
  referenceCount: number;
  referenceFiles: File[];
  lastSubmittedPrompt: string;
  setPrompt: (prompt: string) => void;
  setSelectedPreset: (presetId: string) => void;
  toggleTag: (tag: string) => void;
  setCurrentProjectId: (projectId: string | null) => void;
  setActiveRunId: (runId: string | null) => void;
  setPreviewTab: (tab: PreviewTab) => void;
  setReferenceCount: (count: number) => void;
  setReferenceFiles: (files: File[]) => void;
  clearReferences: () => void;
  setLastSubmittedPrompt: (prompt: string) => void;
}

export const useStudioStore = create<StudioState>((set, get) => ({
  prompt: ru.studio.create.promptDefault,
  selectedPresetId: "builtin:saas-modern",
  selectedTags: [],
  currentProjectId: null,
  activeRunId: null,
  previewTab: "preview",
  referenceCount: 0,
  referenceFiles: [],
  lastSubmittedPrompt: "",
  setPrompt: (prompt) => set({ prompt }),
  setSelectedPreset: (selectedPresetId) => set({ selectedPresetId }),
  toggleTag: (tag) => {
    const current = get().selectedTags;
    set({
      selectedTags: current.includes(tag)
        ? current.filter((item) => item !== tag)
        : [...current, tag],
    });
  },
  setCurrentProjectId: (currentProjectId) => set({ currentProjectId }),
  setActiveRunId: (activeRunId) => set({ activeRunId }),
  setPreviewTab: (previewTab) => set({ previewTab }),
  setReferenceCount: (referenceCount) => set({ referenceCount }),
  setReferenceFiles: (referenceFiles) =>
    set({ referenceFiles, referenceCount: referenceFiles.length }),
  clearReferences: () => set({ referenceFiles: [], referenceCount: 0 }),
  setLastSubmittedPrompt: (lastSubmittedPrompt) => set({ lastSubmittedPrompt }),
}));
