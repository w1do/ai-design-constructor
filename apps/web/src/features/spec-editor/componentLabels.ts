import { ru } from "@/shared/config/ru";
import type { ComponentCategory, ComponentState } from "@/shared/spec/schema";

export const componentStates: ComponentState[] = [
  "default",
  "hover",
  "focus",
  "active",
  "disabled",
  "loading",
  "error",
  "success",
];

export const componentStateLabels: Record<ComponentState, string> = {
  default: ru.studio.components.stateDefault,
  hover: ru.studio.components.stateHover,
  focus: ru.studio.components.stateFocus,
  active: ru.studio.components.stateActive,
  disabled: ru.studio.components.stateDisabled,
  loading: ru.studio.components.stateLoading,
  error: ru.studio.components.stateError,
  success: ru.studio.components.stateSuccess,
};

export const componentCategoryLabels: Record<ComponentCategory, string> = {
  navigation: ru.studio.components.categoryNavigation,
  hero: ru.studio.components.categoryHero,
  content: ru.studio.components.categoryContent,
  commerce: ru.studio.components.categoryCommerce,
  feedback: ru.studio.components.categoryFeedback,
  form: ru.studio.components.categoryForm,
  layout: ru.studio.components.categoryLayout,
  data: ru.studio.components.categoryData,
};
