import { createPresetSpecs } from "@/shared/spec/presets";
import type { Preset, Project, SpecRecord, User } from "../types";
import {
  seedInvitations,
  seedLlm,
  seedMemberships,
  seedPlans,
  seedProjects,
  seedRuns,
  seedSubscriptions,
  seedWorkspaces,
  type RunRecord,
} from "./seed";

export interface MockDb {
  users: User[];
  workspaces: ReturnType<typeof seedWorkspaces>;
  memberships: ReturnType<typeof seedMemberships>;
  invitations: ReturnType<typeof seedInvitations>;
  subscriptions: ReturnType<typeof seedSubscriptions>;
  llm: ReturnType<typeof seedLlm>;
  plans: ReturnType<typeof seedPlans>;
  presets: Preset[];
  projects: Project[];
  specs: Record<string, SpecRecord>;
  runs: RunRecord[];
  exports: import("../types").ExportJob[];
  nextId: number;
  sessionAuthenticated: boolean;
}

export function createPresetList(): Preset[] {
  return createPresetSpecs().map((spec) => ({
    id: spec.meta.slug,
    name: spec.meta.name,
    description: spec.meta.description,
    tags: spec.meta.tags,
    spec,
  }));
}

export function buildSpecRecords(
  projects: Project[],
  presets: Preset[],
): Record<string, SpecRecord> {
  const records: Record<string, SpecRecord> = {};
  for (const project of projects) {
    const preset = presets.find((item) => item.id === project.presetId);
    if (!preset) {
      continue;
    }
    const spec = structuredClone(preset.spec);
    spec.meta.name = project.name;
    records[project.id] = {
      id: `spec-${project.id}`,
      projectId: project.id,
      version: 1,
      spec,
      updatedAt: project.updatedAt,
    };
  }
  return records;
}

export function createMockDb(): MockDb {
  const now = Date.now();
  const presets = createPresetList();
  const projects = seedProjects(now);
  return {
    users: [{ id: "usr-denis", name: "Денис", email: "denis@uiforge.ru" }],
    workspaces: seedWorkspaces(now),
    memberships: seedMemberships(now),
    invitations: seedInvitations(now),
    subscriptions: seedSubscriptions(now),
    llm: seedLlm(now),
    plans: seedPlans(),
    presets,
    projects,
    specs: buildSpecRecords(projects, presets),
    runs: seedRuns(now),
    exports: [],
    nextId: 1000,
    sessionAuthenticated: true,
  };
}

export function nextMockId(db: MockDb, prefix: string): string {
  db.nextId += 1;
  return `${prefix}-${db.nextId}`;
}
