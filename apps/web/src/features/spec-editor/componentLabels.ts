import { ru } from "@/shared/config/ru";
import {
  componentNames,
  componentStates,
  componentVariants,
  type ComponentName,
  type ComponentState,
} from "@/shared/spec/schema";

export const allComponents: readonly ComponentName[] = componentNames;

export const allStates: readonly ComponentState[] = componentStates;

export const componentStateLabels: Record<ComponentState, string> = {
  hover: ru.studio.components.stateHover,
  active: ru.studio.components.stateActive,
  focus: ru.studio.components.stateFocus,
  disabled: ru.studio.components.stateDisabled,
  loading: ru.studio.components.stateLoading,
  error: ru.studio.components.stateError,
};

export function variantsFor(name: ComponentName): readonly string[] {
  return componentVariants[name];
}
