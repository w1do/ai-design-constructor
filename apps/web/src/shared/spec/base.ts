import type { DesignSystemSpec } from "./schema";

export function createBaseSpec(): DesignSystemSpec {
  return {
    meta: {
      name: "SaaS Modern",
      slug: "saas-modern",
      version: "1.0.0",
      description: "Тёмная минималистичная система для SaaS-продуктов с фиолетовыми акцентами.",
      tags: ["SaaS", "Dark", "Minimal", "Modern", "Purple"],
      locale: "ru",
    },
    tokens: {
      colors: {
        background: "#0b0b12",
        surface: "#14141f",
        surfaceRaised: "#1c1c2a",
        text: "#f5f5fa",
        textMuted: "#a6a6be",
        primary: "#6d4dff",
        onPrimary: "#ffffff",
        secondary: "#22d3ee",
        accent: "#a78bfa",
        border: "#2a2a3c",
        success: "#34d399",
        warning: "#fbbf24",
        danger: "#f87171",
      },
      typography: {
        fontFamily: "Inter, system-ui, sans-serif",
        headingFamily: "Inter, system-ui, sans-serif",
        baseSize: 16,
        scaleRatio: 1.25,
        headingWeight: 700,
        bodyWeight: 400,
        lineHeight: 1.55,
      },
      spacing: { unit: 4, section: 72 },
      radii: { sm: 8, md: 12, lg: 16, xl: 24 },
      shadows: {
        sm: "0 1px 2px rgba(0, 0, 0, 0.35)",
        md: "0 12px 32px rgba(0, 0, 0, 0.4)",
        lg: "0 28px 72px rgba(0, 0, 0, 0.5)",
        glow: "0 0 0 1px rgba(109, 77, 255, 0.3), 0 18px 60px rgba(109, 77, 255, 0.32)",
      },
      motion: {
        fast: 140,
        base: 240,
        slow: 420,
        easing: "cubic-bezier(0.22, 1, 0.36, 1)",
      },
      breakpoints: { sm: 640, md: 768, lg: 1024, xl: 1280 },
    },
    components: [
      {
        id: "navbar",
        name: "Navbar",
        category: "navigation",
        description: "Верхняя навигация с логотипом, ссылками и кнопкой действия.",
        variants: [
          {
            name: "Default",
            description: "Прозрачная панель с закреплением при скролле.",
            states: ["default", "hover", "active"],
          },
          {
            name: "Solid",
            description: "Плотная панель на фоне surface.",
            states: ["default", "hover"],
          },
        ],
      },
      {
        id: "hero",
        name: "Hero",
        category: "hero",
        description: "Первый экран с заголовком, подзаголовком и двумя действиями.",
        variants: [
          {
            name: "Split",
            description: "Текст слева, визуал справа.",
            states: ["default", "hover"],
          },
          {
            name: "Centered",
            description: "Центрированный заголовок с иллюстрацией ниже.",
            states: ["default"],
          },
        ],
      },
      {
        id: "feature-grid",
        name: "FeatureGrid",
        category: "content",
        description: "Сетка преимуществ с иконками и короткими подписями.",
        variants: [
          {
            name: "Cards",
            description: "Карточки с иконкой и текстом.",
            states: ["default", "hover"],
          },
          {
            name: "Compact",
            description: "Компактные пункты без подложки.",
            states: ["default", "hover"],
          },
        ],
      },
      {
        id: "pricing",
        name: "Pricing",
        category: "commerce",
        description: "Тарифные карточки с выделением популярного плана.",
        variants: [
          {
            name: "Three tiers",
            description: "Три тарифа с выделенным средним.",
            states: ["default", "hover", "active"],
          },
          {
            name: "Toggle",
            description: "Переключатель месяца и года над карточками.",
            states: ["default", "hover"],
          },
        ],
      },
      {
        id: "faq",
        name: "FAQ",
        category: "content",
        description: "Раскрывающиеся ответы на частые вопросы.",
        variants: [
          {
            name: "Accordion",
            description: "Один открытый вопрос за раз.",
            states: ["default", "hover", "active"],
          },
          {
            name: "Two columns",
            description: "Вопросы в две колонки.",
            states: ["default", "hover"],
          },
        ],
      },
      {
        id: "tabs",
        name: "Tabs",
        category: "navigation",
        description: "Переключатель разделов контента.",
        variants: [
          {
            name: "Underline",
            description: "Подчёркивание активной вкладки.",
            states: ["default", "hover", "active", "focus"],
          },
        ],
      },
      {
        id: "table",
        name: "Table",
        category: "data",
        description: "Таблица сравнения с липким заголовком.",
        variants: [
          { name: "Striped", description: "Чередование фона строк.", states: ["default", "hover"] },
          {
            name: "Compact",
            description: "Уменьшенные отступы ячеек.",
            states: ["default", "hover"],
          },
        ],
      },
      {
        id: "modal",
        name: "Modal",
        category: "feedback",
        description: "Модальное окно с заголовком, текстом и действиями.",
        variants: [
          {
            name: "Centered",
            description: "По центру экрана с оверлеем.",
            states: ["default", "hover", "focus", "disabled"],
          },
        ],
      },
      {
        id: "toast",
        name: "Toast",
        category: "feedback",
        description: "Всплывающее уведомление о результате действия.",
        variants: [
          {
            name: "Success",
            description: "Подтверждение успешного действия.",
            states: ["default", "hover"],
          },
          { name: "Error", description: "Сообщение об ошибке.", states: ["default"] },
        ],
      },
      {
        id: "button",
        name: "Button",
        category: "form",
        description: "Кнопки действий с вариантами и состояниями.",
        variants: [
          {
            name: "Primary",
            description: "Основное действие.",
            states: ["default", "hover", "active", "focus", "disabled", "loading"],
          },
          {
            name: "Secondary",
            description: "Второстепенное действие.",
            states: ["default", "hover", "focus"],
          },
          {
            name: "Outline",
            description: "Действие с контуром.",
            states: ["default", "hover", "focus"],
          },
          { name: "Ghost", description: "Действие без подложки.", states: ["default", "hover"] },
          {
            name: "Danger",
            description: "Необратимое действие.",
            states: ["default", "hover", "disabled"],
          },
        ],
      },
      {
        id: "input",
        name: "Input",
        category: "form",
        description: "Поля ввода с подписью, подсказкой и ошибкой.",
        variants: [
          {
            name: "Default",
            description: "Стандартное поле.",
            states: ["default", "hover", "focus", "disabled", "error"],
          },
          {
            name: "With icon",
            description: "Поле с иконкой слева.",
            states: ["default", "hover", "focus"],
          },
        ],
      },
      {
        id: "card",
        name: "Card",
        category: "layout",
        description: "Карточка контента с заголовком и описанием.",
        variants: [
          { name: "Elevated", description: "Карточка с тенью.", states: ["default", "hover"] },
          { name: "Outlined", description: "Карточка с контуром.", states: ["default", "hover"] },
        ],
      },
    ],
    page_composition: {
      sections: [
        { id: "navigation", component: "navbar", title: "Навигация" },
        { id: "hero", component: "hero", title: "Первый экран" },
        { id: "features", component: "feature-grid", title: "Преимущества" },
        { id: "pricing", component: "pricing", title: "Тарифы" },
        { id: "faq", component: "faq", title: "Вопросы и ответы" },
        { id: "cta", component: "card", title: "Призыв к действию" },
      ],
    },
  };
}
