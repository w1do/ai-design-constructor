import type { ComponentName } from "./schema";

export const componentCategories: Record<string, readonly ComponentName[]> = {
  Buttons: ["Button"],
  Inputs: ["Input", "Select", "Switch"],
  Forms: ["Form"],
  Cards: ["Card", "PricingCards", "FeatureGrid", "Hero"],
  Badges: ["Badge"],
  Navigation: ["Navbar", "Footer"],
  Modals: ["Modal", "Toast"],
  Dropdowns: ["Dropdown", "Accordion"],
  Tabs: ["Tabs"],
  Tables: ["Table"],
  Tooltips: ["Tooltip"],
  Avatars: ["Avatar"],
};
