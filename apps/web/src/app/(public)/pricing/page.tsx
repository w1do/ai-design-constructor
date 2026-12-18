import type { Metadata } from "next";
import { PricingView } from "@/features/pricing/PricingView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.pages.pricing.title,
  description: ru.pages.pricing.subtitle,
};

export default function PricingPage() {
  return <PricingView />;
}
