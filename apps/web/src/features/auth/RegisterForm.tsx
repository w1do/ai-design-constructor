"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ensureWorkspace } from "@/shared/api/bootstrap";
import { apiErrorMessage } from "@/shared/api/errors";
import { api } from "@/shared/api/endpoints";
import { env } from "@/shared/config/env";
import { ru } from "@/shared/config/ru";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function RegisterForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const a = ru.pages.auth;

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (name.trim().length < 2) {
      setError(a.nameRequired);
      return;
    }
    if (!emailPattern.test(email.trim())) {
      setError(a.invalidEmail);
      return;
    }
    if (password.length < 10) {
      setError(a.passwordShort);
      return;
    }
    setPending(true);
    try {
      await api.register({ email: email.trim(), password, display_name: name.trim() });
      await api.login({ email: email.trim(), password });
      await ensureWorkspace(name.trim());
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
        <Label htmlFor="register-name">{a.name}</Label>
        <Input
          id="register-name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder={a.namePlaceholder}
          autoComplete="name"
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="register-email">{a.email}</Label>
        <Input
          id="register-email"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder={a.emailPlaceholder}
          autoComplete="email"
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="register-password">{a.password}</Label>
        <Input
          id="register-password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          placeholder={a.passwordPlaceholder}
          autoComplete="new-password"
        />
      </div>
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error}
        </p>
      ) : null}
      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? a.submitting : a.submitRegister}
      </Button>
      <p className="text-muted text-xs leading-relaxed">
        {env.apiMocking ? a.demoNote : a.realNote}
      </p>
      <p className="text-muted text-sm">
        {a.toLogin}{" "}
        <Link href="/login" className="font-medium text-[color:var(--accent-text)] hover:underline">
          {a.toLoginLink}
        </Link>
      </p>
    </form>
  );
}
