"use client";

import { create } from "zustand";
import { createBaseSpec } from "@/shared/spec/base";
import { contrastIssues, type ContrastIssue } from "@/shared/spec/colors";
import { applyJsonPatch, invertJsonPatch, type JsonPatch } from "@/shared/spec/patch";
import { designSystemSpecSchema, type DesignSystemSpec } from "@/shared/spec/schema";

export interface SpecEditError {
  kind: "schema" | "contrast";
  path: string | null;
  issue?: ContrastIssue;
}

interface HistoryEntry {
  forward: JsonPatch;
  backward: JsonPatch;
}

interface SpecStore {
  spec: DesignSystemSpec;
  baseline: DesignSystemSpec;
  past: HistoryEntry[];
  future: HistoryEntry[];
  error: SpecEditError | null;
  replaceSpec: (spec: DesignSystemSpec) => boolean;
  resetToBaseline: () => void;
  applyPatch: (patch: JsonPatch) => boolean;
  changeToken: (path: string, value: unknown) => boolean;
  undo: () => void;
  redo: () => void;
}

interface CandidateResult {
  spec: DesignSystemSpec | null;
  error: SpecEditError | null;
}

function checkCandidate(candidate: unknown): CandidateResult {
  const parsed = designSystemSpecSchema.safeParse(candidate);
  if (!parsed.success) {
    const issuePath = parsed.error.issues[0]?.path.join("/") ?? "";
    return {
      spec: null,
      error: { kind: "schema", path: issuePath ? `/${issuePath}` : null },
    };
  }
  const issue = contrastIssues(parsed.data)[0];
  if (issue) {
    return { spec: null, error: { kind: "contrast", path: issue.foregroundPath, issue } };
  }
  return { spec: parsed.data, error: null };
}

export const useSpecStore = create<SpecStore>((set, get) => ({
  spec: createBaseSpec(),
  baseline: createBaseSpec(),
  past: [],
  future: [],
  error: null,
  replaceSpec: (nextSpec) => {
    const result = checkCandidate(nextSpec);
    if (!result.spec) {
      set({ error: result.error });
      return false;
    }
    set({ spec: result.spec, baseline: result.spec, past: [], future: [], error: null });
    return true;
  },
  resetToBaseline: () => {
    set((state) => ({
      spec: structuredClone(state.baseline),
      past: [],
      future: [],
      error: null,
    }));
  },
  applyPatch: (patch) => {
    const { spec, past } = get();
    let candidate: DesignSystemSpec;
    let backward: JsonPatch;
    try {
      backward = invertJsonPatch(spec, patch);
      candidate = applyJsonPatch(spec, patch);
    } catch {
      set({ error: { kind: "schema", path: patch[0]?.path ?? null } });
      return false;
    }
    const result = checkCandidate(candidate);
    if (!result.spec) {
      const failure = result.error ?? { kind: "schema" as const, path: null };
      set({ error: { ...failure, path: patch[0]?.path ?? failure.path } });
      return false;
    }
    set({
      spec: result.spec,
      past: [...past.slice(-99), { forward: patch, backward }],
      future: [],
      error: null,
    });
    return true;
  },
  changeToken: (path, value) => get().applyPatch([{ op: "replace", path, value }]),
  undo: () => {
    const { past, future, spec } = get();
    const entry = past[past.length - 1];
    if (!entry) {
      return;
    }
    const result = checkCandidate(applyJsonPatch(spec, entry.backward));
    if (!result.spec) {
      set({ error: result.error });
      return;
    }
    set({
      spec: result.spec,
      past: past.slice(0, -1),
      future: [entry, ...future],
      error: null,
    });
  },
  redo: () => {
    const { past, future, spec } = get();
    const entry = future[0];
    if (!entry) {
      return;
    }
    const result = checkCandidate(applyJsonPatch(spec, entry.forward));
    if (!result.spec) {
      set({ error: result.error });
      return;
    }
    set({
      spec: result.spec,
      past: [...past, entry],
      future: future.slice(1),
      error: null,
    });
  },
}));
