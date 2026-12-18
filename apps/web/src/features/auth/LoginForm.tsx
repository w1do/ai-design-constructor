"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { ensureWorkspace } from "@/shared/api/bootstrap";
import { apiErrorMessage } from "@/shared/api/errors";
import { api } from "@/shared/api/endpoints";
import { useQueryClient } from "@tanstack/react-query";
import { env } from "@/shared/config/env";
import { ru } from "@/shared/config/ru";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function LoginForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const a = ru.pages.auth;

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!emailPattern.test(email.trim())) {
      setError(a.invalidEmail);
      return;
    }
    if (password.length < 1) {
      setError(a.passwordRequired);
      return;
    }
    setPending(true);
    try {
      await api.login({ email: email.trim(), password });
      await ensureWorkspace(a.defaultWorkspace);
      queryClient.clear();
      router.push("/");
    } catch (mutationError) {
      setError(apiErrorMessage(mutationError));
    } finally {
      setPending(false);
    }
  };

  return (
    <form className="mt-5 space-y-4" onSubmit={submit} noValidate>
      <div className="space-y-1.5">
        <Label htmlFor="login-email">{a.email}</Label>
        <Input
          id="login-email"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder={a.emailPlaceholder}
          autoComplete="email"
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="login-password">{a.password}</Label>
        <Input
          id="login-password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          placeholder={a.passwordPlaceholder}
          autoComplete="current-password"
        />
      </div>
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error}
        </p>
      ) : null}
      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? a.submitting : a.submitLogin}
      </Button>
      <p className="text-muted text-xs leading-relaxed">
        {env.apiMocking ? a.demoNote : a.realNote}
      </p>
      <p className="text-muted text-sm">
        {a.toRegister}{" "}
        <Link
          href="/register"
          className="font-medium text-[color:var(--accent-text)] hover:underline"
        >
          {a.toRegisterLink}
        </Link>
      </p>
    </form>
  );
}
