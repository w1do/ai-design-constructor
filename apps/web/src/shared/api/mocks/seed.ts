import type {
  Invitation,
  LlmSettings,
  Membership,
  Plan,
  Project,
  Subscription,
  Workspace,
} from "../types";

const day = 86_400_000;
const hour = 3_600_000;

export interface RunRecord {
  id: string;
  projectId: string;
  workspaceId: string;
  prompt: string;
  presetId: string;
  startedAt: number;
  stageDurationMs: number;
  outcome: "succeeded" | "partial" | "error";
  error: string | null;
}

export function seedPlans(): Plan[] {
  return [
    {
      code: "free",
      name: "Free",
      description: "Для знакомства со студией и первых экспериментов.",
      monthlyPriceMinor: 0,
      yearlyPriceMinor: 0,
      currency: "RUB",
      limits: { projects: 3, generationsPerMonth: 5, members: 2, presets: 2 },
      features: ["3 проекта", "5 генераций в месяц", "2 участника", "2 пресета"],
      whiteLabel: false,
      prioritySupport: false,
      popular: false,
    },
    {
      code: "pro",
      name: "Pro",
      description: "Для продуктовых команд и фрилансеров.",
      monthlyPriceMinor: 199_000,
      yearlyPriceMinor: 1_990_000,
      currency: "RUB",
      limits: { projects: 25, generationsPerMonth: 100, members: 10, presets: 8 },
      features: [
        "25 проектов",
        "100 генераций в месяц",
        "10 участников",
        "Все 8 пресетов",
        "Экспорт React, Astro и Tailwind",
      ],
      whiteLabel: false,
      prioritySupport: false,
      popular: true,
    },
    {
      code: "studio",
      name: "Studio",
      description: "Для студий и агентств с несколькими клиентами.",
      monthlyPriceMinor: 599_000,
      yearlyPriceMinor: 5_990_000,
      currency: "RUB",
      limits: { projects: 200, generationsPerMonth: 1_000, members: 50, presets: 50 },
      features: [
        "200 проектов",
        "1 000 генераций в месяц",
        "50 участников",
        "White Label-брендирование",
        "Приоритетная поддержка",
      ],
      whiteLabel: true,
      prioritySupport: true,
      popular: false,
    },
  ];
}

export function seedWorkspaces(now: number): Workspace[] {
  return [
    {
      id: "ws-studio",
      name: "Пурпур Студия",
      slug: "purple-studio",
      role: "admin",
      plan: "pro",
      branding: { logoUrl: null, name: "Пурпур Студия", theme: "dark" },
      createdAt: new Date(now - 120 * day).toISOString(),
    },
    {
      id: "ws-personal",
      name: "Личное пространство",
      slug: "personal",
      role: "admin",
      plan: "free",
      branding: { logoUrl: null, name: "Личное пространство", theme: "system" },
      createdAt: new Date(now - 10 * day).toISOString(),
    },
  ];
}

export function seedMemberships(now: number): Record<string, Membership[]> {
  return {
    "ws-studio": [
      {
        id: "mem-denis",
        userId: "usr-denis",
        name: "Денис",
        email: "denis@uiforge.ru",
        role: "admin",
        joinedAt: new Date(now - 120 * day).toISOString(),
      },
      {
        id: "mem-maria",
        userId: "usr-maria",
        name: "Мария Ким",
        email: "maria@uiforge.ru",
        role: "editor",
        joinedAt: new Date(now - 64 * day).toISOString(),
      },
      {
        id: "mem-ilya",
        userId: "usr-ilya",
        name: "Илья Волков",
        email: "ilya@uiforge.ru",
        role: "viewer",
        joinedAt: new Date(now - 21 * day).toISOString(),
      },
    ],
    "ws-personal": [
      {
        id: "mem-denis-personal",
        userId: "usr-denis",
        name: "Денис",
        email: "denis@uiforge.ru",
        role: "admin",
        joinedAt: new Date(now - 10 * day).toISOString(),
      },
    ],
  };
}

export function seedInvitations(now: number): Record<string, Invitation[]> {
  return {
    "ws-studio": [
      {
        id: "inv-anna",
        email: "anna@studio.ru",
        role: "editor",
        status: "pending",
        createdAt: new Date(now - 2 * day).toISOString(),
      },
    ],
    "ws-personal": [],
  };
}

export function seedSubscriptions(now: number): Record<string, Subscription> {
  return {
    "ws-studio": {
      workspaceId: "ws-studio",
      plan: "pro",
      period: "month",
      status: "active",
      renewsAt: new Date(now + 14 * day).toISOString(),
      usage: { projects: 5, generations: 18, members: 3, presets: 8 },
    },
    "ws-personal": {
      workspaceId: "ws-personal",
      plan: "free",
      period: "month",
      status: "active",
      renewsAt: new Date(now + 26 * day).toISOString(),
      usage: { projects: 1, generations: 1, members: 1, presets: 2 },
    },
  };
}

export function seedLlm(now: number): Record<string, LlmSettings> {
  return {
    "ws-studio": {
      provider: "OpenCode-Go",
      baseUrl: "https://opencode.ai/zen/go/v1",
      model: "deepseek-v4.1-flash",
      apiKeyMasked: "••••••••3f7a",
      configured: true,
      status: "ok",
      statusMessage: "Модель отвечает",
      lastCheckedAt: new Date(now - 3 * hour).toISOString(),
    },
    "ws-personal": {
      provider: "OpenCode-Go",
      baseUrl: "https://opencode.ai/zen/go/v1",
      model: "deepseek-v4.1-flash",
      apiKeyMasked: null,
      configured: false,
      status: "unknown",
      statusMessage: null,
      lastCheckedAt: null,
    },
  };
}

export function seedProjects(now: number): Project[] {
  return [
    {
      id: "prj-saas",
      workspaceId: "ws-studio",
      name: "SaaS Analytics Kit",
      description: "Дашборд аналитики для B2B SaaS",
      presetId: "saas-modern",
      status: "generating",
      createdAt: new Date(now - 2 * day).toISOString(),
      updatedAt: new Date(now - 5 * 60_000).toISOString(),
    },
    {
      id: "prj-shop",
      workspaceId: "ws-studio",
      name: "Магазин керамики",
      description: "Витрина ручной керамики с каталогом",
      presetId: "e-commerce",
      status: "ready",
      createdAt: new Date(now - 9 * day).toISOString(),
      updatedAt: new Date(now - 1 * day).toISOString(),
    },
    {
      id: "prj-realty",
      workspaceId: "ws-studio",
      name: "Дом на Новой",
      description: "Лендинг жилого комплекса",
      presetId: "real-estate",
      status: "ready",
      createdAt: new Date(now - 14 * day).toISOString(),
      updatedAt: new Date(now - 2 * day).toISOString(),
    },
    {
      id: "prj-agency",
      workspaceId: "ws-studio",
      name: "Агентство Orbits",
      description: "Портфолио digital-агентства",
      presetId: "agency",
      status: "ready",
      createdAt: new Date(now - 19 * day).toISOString(),
      updatedAt: new Date(now - 3 * day).toISOString(),
    },
    {
      id: "prj-landing",
      workspaceId: "ws-studio",
      name: "Курс по вайб-кодингу",
      description: "Черновик лендинга онлайн-курса",
      presetId: "landing-page",
      status: "draft",
      createdAt: new Date(now - 4 * hour).toISOString(),
      updatedAt: new Date(now - 4 * hour).toISOString(),
    },
    {
      id: "prj-personal",
      workspaceId: "ws-personal",
      name: "Портфолио Дениса",
      description: "Личный сайт-портфолио",
      presetId: "portfolio",
      status: "ready",
      createdAt: new Date(now - 8 * day).toISOString(),
      updatedAt: new Date(now - 6 * hour).toISOString(),
    },
  ];
}

export function seedRuns(now: number): RunRecord[] {
  return [
    {
      id: "run-seed",
      projectId: "prj-saas",
      workspaceId: "ws-studio",
      prompt:
        "Создай современный UI kit для SaaS продукта в стиле dark minimal, с фиолетовыми акцентами",
      presetId: "saas-modern",
      startedAt: now - 150_000,
      stageDurationMs: 60_000,
      outcome: "succeeded",
      error: null,
    },
  ];
}
