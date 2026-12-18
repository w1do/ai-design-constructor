import type { Metadata } from "next";
import { AuthPanel } from "@/features/auth/AuthPanel";
import { LoginForm } from "@/features/auth/LoginForm";
import { ru } from "@/shared/config/ru";

export const metadata: Metadata = {
  title: "Вход",
  description: ru.pages.auth.loginSubtitle,
};

export default function LoginPage() {
  return (
    <AuthPanel title={ru.pages.auth.loginTitle} subtitle={ru.pages.auth.loginSubtitle}>
      <LoginForm />
    </AuthPanel>
  );
}
