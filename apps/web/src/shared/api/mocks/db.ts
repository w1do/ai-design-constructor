import type {
  Branding,
  Invitation,
  Member,
  Payment,
  Plan,
  PresetDetail,
  Project,
  Reference,
  SpecRecord,
  Subscription,
  Workspace,
} from "../types";
import {
  mockIds,
  seedBrandings,
  seedInvitations,
  seedPayments,
  seedPlans,
  seedPresets,
  seedProjectPresets,
  seedProjects,
  seedRuns,
  seedSpecs,
  seedSubscriptions,
  seedUsers,
  seedWorkspaces,
  type MockExport,
  type MockUser,
  type RunRecord,
} from "./seed";

export interface MockDb {
  users: MockUser[];
  currentUserId: string;
  workspaces: Workspace[];
  memberships: Record<string, Member[]>;
  invitations: Record<string, Invitation[]>;
  brandings: Record<string, Branding>;
  logos: Record<string, Blob>;
  subscriptions: Record<string, Subscription>;
  payments: Record<string, Payment[]>;
  plans: Plan[];
  presets: PresetDetail[];
  projects: Project[];
  projectPresets: Record<string, string>;
  specs: Record<string, SpecRecord[]>;
  references: Record<string, Reference[]>;
  runs: RunRecord[];
  exports: Record<string, MockExport>;
  sessionAuthenticated: boolean;
  checkoutFailure: boolean;
  llmConfigured: boolean;
  llmFailure: boolean;
  nextId: number;
}

export function createMockDb(): MockDb {
  const now = Date.now();
  const workspaceSeed = seedWorkspaces(now);
  return {
    users: seedUsers(),
    currentUserId: mockIds.user,
    workspaces: workspaceSeed.workspaces,
    memberships: workspaceSeed.memberships,
    invitations: seedInvitations(now),
    brandings: seedBrandings(now),
    logos: {},
    subscriptions: seedSubscriptions(now),
    payments: seedPayments(now),
    plans: seedPlans(),
    presets: seedPresets(),
    projects: seedProjects(now),
    projectPresets: seedProjectPresets(),
    specs: seedSpecs(now),
    references: {},
    runs: seedRuns(now),
    exports: {},
    sessionAuthenticated: true,
    checkoutFailure: false,
    llmConfigured: true,
    llmFailure: false,
    nextId: 1000,
  };
}

export function nextMockId(db: MockDb, prefix: string): string {
  db.nextId += 1;
  const counter = db.nextId.toString(16).padStart(12, "0");
  const normalized = prefix
    .replace(/[^a-f0-9]/gi, "0")
    .padEnd(8, "0")
    .slice(0, 8);
  return `${normalized}-0000-4000-8000-${counter}`;
}
