import type { Metadata } from "next";
import { BillingStatusView } from "@/features/billing/BillingStatusView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.pages.billing.success.title,
  description: ru.pages.billing.success.description,
};

export default function BillingSuccessPage() {
  return <BillingStatusView status="success" />;
}
