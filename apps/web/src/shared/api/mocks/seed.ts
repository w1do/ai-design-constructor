import { presetDefinitions } from "@/shared/spec/presets";
import type {
  Branding,
  Invitation,
  Member,
  Payment,
  Plan,
  PresetDetail,
  Project,
  SpecRecord,
  Subscription,
  User,
} from "../types";

const day = 86_400_000;
const hour = 3_600_000;

export const mockIds = {
  user: "11111111-1111-4111-8111-111111111111",
  wsStudio: "22222222-2222-4222-8222-222222222222",
  wsPersonal: "33333333-3333-4333-8333-333333333333",
  maria: "44444444-4444-4444-8444-444444444444",
  ilya: "55555555-5555-4555-8555-555555555555",
  invitation: "66666666-6666-4666-8666-666666666666",
  projectSaas: "a1111111-1111-4111-8111-111111111111",
  projectShop: "a2222222-2222-4222-8222-222222222222",
  projectPersonal: "a3333333-3333-4333-8333-333333333333",
  runSeed: "b1111111-1111-4111-8111-111111111111",
  specSaas: "c1111111-1111-4111-8111-111111111111",
  specShop: "c2222222-2222-4222-8222-222222222222",
  specPersonal: "c3333333-3333-4333-8333-333333333333",
  payment: "d1111111-1111-4111-8111-111111111111",
} as const;

export interface MockUser extends User {
  password: string;
}

export interface RunRecord {
  id: string;
  project_id: string;
  workspace_id: string;
  prompt: string | null;
  reference_ids: string[];
  references_count: number;
  started_at_ms: number;
  stage_duration_ms: number;
  outcome: "succeeded" | "partial" | "failed";
  error_code: string | null;
  error_message: string | null;
  attempt: number;
  parent_run_id: string | null;
  spec_version: number | null;
  applied: boolean;
}

export interface MockExport {
  job: import("../types").ExportJob;
  blob: Blob;
}

export function seedUsers(): MockUser[] {
  return [
    {
      id: mockIds.user,
      email: "denis@uiforge.ru",
      display_name: "Денис",
      password: "correct-horse-battery",
    },
  ];
}

export function seedPlans(): Plan[] {
  return [
    {
      code: "free",
      name: "Free",
      price_minor: 0,
      currency: "RUB",
      white_label: false,
      limits: { projects: 1, generations_per_month: 10, presets: 3, members: 1 },
    },
    {
      code: "pro",
      name: "Pro",
      price_minor: 199_000,
      currency: "RUB",
      white_label: false,
      limits: { projects: 5, generations_per_month: 100, presets: 20, members: 5 },
    },
    {
      code: "studio",
      name: "Studio",
      price_minor: 499_000,
      currency: "RUB",
      white_label: true,
      limits: { projects: 50, generations_per_month: 1000, presets: 100, members: 25 },
    },
  ];
}

export function seedWorkspaces(now: number) {
  return {
    workspaces: [
      {
        id: mockIds.wsStudio,
        name: "Пурпур Студия",
        slug: "purple-studio",
        role: "admin" as const,
        created_at: new Date(now - 120 * day).toISOString(),
        updated_at: new Date(now - 120 * day).toISOString(),
      },
      {
        id: mockIds.wsPersonal,
        name: "Личное пространство",
        slug: "personal",
        role: "admin" as const,
        created_at: new Date(now - 10 * day).toISOString(),
        updated_at: new Date(now - 10 * day).toISOString(),
      },
    ],
    memberships: {
      [mockIds.wsStudio]: [
        {
          user_id: mockIds.user,
          email: "denis@uiforge.ru",
          display_name: "Денис",
          role: "admin" as const,
          joined_at: new Date(now - 120 * day).toISOString(),
        },
        {
          user_id: mockIds.maria,
          email: "maria@uiforge.ru",
          display_name: "Мария Ким",
          role: "editor" as const,
          joined_at: new Date(now - 64 * day).toISOString(),
        },
        {
          user_id: mockIds.ilya,
          email: "ilya@uiforge.ru",
          display_name: "Илья Волков",
          role: "viewer" as const,
          joined_at: new Date(now - 21 * day).toISOString(),
        },
      ],
      [mockIds.wsPersonal]: [
        {
          user_id: mockIds.user,
          email: "denis@uiforge.ru",
          display_name: "Денис",
          role: "admin" as const,
          joined_at: new Date(now - 10 * day).toISOString(),
        },
      ],
    } satisfies Record<string, Member[]>,
  };
}

export function seedInvitations(now: number): Record<string, Invitation[]> {
  return {
    [mockIds.wsStudio]: [
      {
        id: mockIds.invitation,
        email: "anna@studio.ru",
        role: "editor",
        expires_at: new Date(now + 5 * day).toISOString(),
        expired: false,
        created_at: new Date(now - 2 * day).toISOString(),
      },
    ],
    [mockIds.wsPersonal]: [],
  };
}

export function seedSubscriptions(now: number): Record<string, Subscription> {
  return {
    [mockIds.wsStudio]: {
      workspace_id: mockIds.wsStudio,
      plan: "pro",
      plan_name: "Pro",
      status: "active",
      current_period_end: new Date(now + 14 * day).toISOString(),
      white_label_available: false,
      limits: { projects: 5, generations_per_month: 100, presets: 20, members: 5 },
      usage: {
        period_start: new Date(now - 15 * day).toISOString().slice(0, 10),
        projects: 2,
        generations: 1,
        presets: 0,
        members: 3,
      },
    },
    [mockIds.wsPersonal]: {
      workspace_id: mockIds.wsPersonal,
      plan: "free",
      plan_name: "Free",
      status: "active",
      current_period_end: null,
      white_label_available: false,
      limits: { projects: 1, generations_per_month: 10, presets: 3, members: 1 },
      usage: {
        period_start: new Date(now - 10 * day).toISOString().slice(0, 10),
        projects: 1,
        generations: 0,
        presets: 0,
        members: 1,
      },
    },
  };
}

export function seedBrandings(now: number): Record<string, Branding> {
  return {
    [mockIds.wsStudio]: {
      workspace_id: mockIds.wsStudio,
      display_name: "Пурпур Студия",
      theme: { primary: "#6D4DFF" },
      logo_url: null,
      logo_content_type: null,
      logo_size_bytes: null,
      logo_updated_at: null,
      updated_at: new Date(now - day).toISOString(),
      white_label_available: false,
    },
    [mockIds.wsPersonal]: {
      workspace_id: mockIds.wsPersonal,
      display_name: null,
      theme: {},
      logo_url: null,
      logo_content_type: null,
      logo_size_bytes: null,
      logo_updated_at: null,
      updated_at: null,
      white_label_available: false,
    },
  };
}

export function seedPresets(): PresetDetail[] {
  return presetDefinitions.map((definition) => ({
    id: definition.id,
    source: "builtin",
    name: definition.name,
    description: definition.description,
    project_type: definition.projectType,
    tags: [...definition.tags],
    created_at: null,
    content: structuredClone(definition.spec) as unknown as Record<string, unknown>,
  }));
}

export function seedProjects(now: number): Project[] {
  return [
    {
      id: mockIds.projectSaas,
      workspace_id: mockIds.wsStudio,
      name: "SaaS Analytics Kit",
      description: "Дашборд аналитики для B2B SaaS",
      created_by_user_id: mockIds.user,
      created_at: new Date(now - 2 * day).toISOString(),
      updated_at: new Date(now - 5 * 60_000).toISOString(),
    },
    {
      id: mockIds.projectShop,
      workspace_id: mockIds.wsStudio,
      name: "Магазин керамики",
      description: "Витрина ручной керамики с каталогом",
      created_by_user_id: mockIds.user,
      created_at: new Date(now - 9 * day).toISOString(),
      updated_at: new Date(now - 1 * day).toISOString(),
    },
    {
      id: mockIds.projectPersonal,
      workspace_id: mockIds.wsPersonal,
      name: "Портфолио Дениса",
      description: "Личный сайт-портфолио",
      created_by_user_id: mockIds.user,
      created_at: new Date(now - 8 * day).toISOString(),
      updated_at: new Date(now - 6 * hour).toISOString(),
    },
  ];
}

function specContent(presetName: string, projectName: string): Record<string, unknown> {
  const definition =
    presetDefinitions.find((item) => item.name === presetName) ?? presetDefinitions[0];
  const spec = structuredClone(definition.spec);
  spec.meta.name = projectName;
  return spec as unknown as Record<string, unknown>;
}

export function seedSpecs(now: number): Record<string, SpecRecord[]> {
  const projects = seedProjects(now);
  const saas = projects.find((item) => item.id === mockIds.projectSaas);
  const shop = projects.find((item) => item.id === mockIds.projectShop);
  const personal = projects.find((item) => item.id === mockIds.projectPersonal);
  const record = (
    id: string,
    project: Project | undefined,
    presetName: string,
  ): SpecRecord | null => {
    if (!project) {
      return null;
    }
    return {
      id,
      workspace_id: project.workspace_id,
      project_id: project.id,
      version: 1,
      content: specContent(presetName, project.name),
      openspec: null,
      created_at: project.created_at,
      updated_at: project.updated_at,
    };
  };
  const entries: Array<[string, SpecRecord | null]> = [
    [mockIds.projectSaas, record(mockIds.specSaas, saas, "SaaS Modern")],
    [mockIds.projectShop, record(mockIds.specShop, shop, "E-commerce Editorial")],
    [mockIds.projectPersonal, record(mockIds.specPersonal, personal, "Portfolio Studio")],
  ];
  const specs: Record<string, SpecRecord[]> = {};
  for (const [projectId, item] of entries) {
    if (item) {
      specs[projectId] = [item];
    }
  }
  return specs;
}

export function seedRuns(now: number): RunRecord[] {
  return [
    {
      id: mockIds.runSeed,
      project_id: mockIds.projectSaas,
      workspace_id: mockIds.wsStudio,
      prompt:
        "Создай современный UI kit для SaaS продукта в стиле dark minimal, с фиолетовыми акцентами",
      reference_ids: [],
      references_count: 0,
      started_at_ms: now - 150_000,
      stage_duration_ms: 60_000,
      outcome: "succeeded",
      error_code: null,
      error_message: null,
      attempt: 1,
      parent_run_id: null,
      spec_version: 1,
      applied: true,
    },
  ];
}

export function seedPayments(now: number): Record<string, Payment[]> {
  return {
    [mockIds.wsStudio]: [
      {
        id: mockIds.payment,
        plan_code: "pro",
        amount_minor: 199_000,
        currency: "RUB",
        status: "succeeded",
        failure_reason: null,
        message: "Оплата подтверждена, тариф обновлён",
        created_at: new Date(now - 30 * day).toISOString(),
        paid_at: new Date(now - 30 * day + 60_000).toISOString(),
      },
    ],
    [mockIds.wsPersonal]: [],
  };
}

export function seedProjectPresets(): Record<string, string> {
  return {
    [mockIds.projectSaas]: "builtin:saas-modern",
    [mockIds.projectShop]: "builtin:e-commerce-editorial",
    [mockIds.projectPersonal]: "builtin:portfolio-studio",
  };
}
