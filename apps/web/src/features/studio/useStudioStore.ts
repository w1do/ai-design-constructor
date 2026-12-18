"use client";

import { create } from "zustand";
import { ru } from "@/shared/config/ru";

interface StudioState {
  prompt: string;
  selectedPresetId: string;
  selectedTags: string[];
  currentProjectId: string | null;
  activeRunId: string | null;
  referenceCount: number;
  lastSubmittedPrompt: string;
  setPrompt: (prompt: string) => void;
  setSelectedPreset: (presetId: string) => void;
  toggleTag: (tag: string) => void;
  setCurrentProjectId: (projectId: string | null) => void;
  setActiveRunId: (runId: string | null) => void;
  setReferenceCount: (count: number) => void;
  setLastSubmittedPrompt: (prompt: string) => void;
}

export const useStudioStore = create<StudioState>((set, get) => ({
  prompt: ru.studio.create.promptDefault,
  selectedPresetId: "saas-modern",
  selectedTags: [],
  currentProjectId: null,
  activeRunId: null,
  referenceCount: 0,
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
  setReferenceCount: (referenceCount) => set({ referenceCount }),
  setLastSubmittedPrompt: (lastSubmittedPrompt) => set({ lastSubmittedPrompt }),
}));
