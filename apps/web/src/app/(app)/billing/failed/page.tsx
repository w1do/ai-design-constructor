import type { Metadata } from "next";
import { BillingStatusView } from "@/features/billing/BillingStatusView";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: ru.pages.billing.failed.title,
  description: ru.pages.billing.failed.description,
};

export default function BillingFailedPage() {
  return <BillingStatusView status="failed" />;
}
