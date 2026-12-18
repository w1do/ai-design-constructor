import {
  Bot,
  FolderKanban,
  Home,
  LayoutTemplate,
  PanelsTopLeft,
  Settings,
  type LucideIcon,
} from "lucide-react";
import { ru } from "./ru";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  exact?: boolean;
}

export const mainNav: NavItem[] = [
  { href: "/", label: ru.nav.home, icon: Home, exact: true },
  { href: "/projects", label: ru.nav.projects, icon: FolderKanban },
  { href: "/ui-kit", label: ru.nav.uiKit, icon: PanelsTopLeft },
  { href: "/templates", label: ru.nav.templates, icon: LayoutTemplate },
  { href: "/agents", label: ru.nav.agents, icon: Bot },
  { href: "/settings", label: ru.nav.settings, icon: Settings },
];
