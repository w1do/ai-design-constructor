import type { Metadata } from "next";
import { AuthPanel } from "@/features/auth/AuthPanel";
import { RegisterForm } from "@/features/auth/RegisterForm";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: "Регистрация",
  description: ru.pages.auth.registerSubtitle,
};

export default function RegisterPage() {
  return (
    <AuthPanel title={ru.pages.auth.registerTitle} subtitle={ru.pages.auth.registerSubtitle}>
      <RegisterForm />
    </AuthPanel>
  );
}
