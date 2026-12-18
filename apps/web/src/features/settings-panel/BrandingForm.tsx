"use client";

import { LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useState, type ChangeEvent, type FormEvent } from "react";
import { apiErrorMessage } from "@/shared/api/errors";
import { useActiveWorkspace, useUpdateBranding } from "@/shared/api/hooks/useWorkspaces";
import type { ThemePreference } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { toast } from "@/shared/ui/toast";

const allowedLogoTypes = ["image/png", "image/jpeg", "image/webp", "image/svg+xml"];
const maxLogoBytes = 1024 * 1024;

export function BrandingForm({ compact = false }: { compact?: boolean }) {
  const { activeWorkspaceId, workspace } = useActiveWorkspace();
  const updateBranding = useUpdateBranding(activeWorkspaceId);
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [themeDraft, setThemeDraft] = useState<ThemePreference | null>(null);
  const [logoDraft, setLogoDraft] = useState<string | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const b = ru.workspace.branding;
  const locked = !workspace || workspace.plan !== "studio";
  const name = nameDraft ?? workspace?.branding.name ?? "";
  const theme = themeDraft ?? workspace?.branding.theme ?? "dark";
  const logo = logoDraft === undefined ? (workspace?.branding.logoUrl ?? null) : logoDraft;

  const handleLogo = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }
    if (!allowedLogoTypes.includes(file.type)) {
      setError(b.invalidLogoType);
      return;
    }
    if (file.size > maxLogoBytes) {
      setError(b.logoTooLarge);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setLogoDraft(reader.result);
        setError(null);
      }
    };
    reader.onerror = () => setError(b.error);
    reader.readAsDataURL(file);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (locked) {
      return;
    }
    const trimmed = name.trim();
    if (trimmed.length < 2) {
      setError(b.nameRequired);
      return;
    }
    setError(null);
    updateBranding.mutate(
      {
        name: trimmed,
        theme,
        logoUrl: logoDraft === undefined ? undefined : logoDraft,
      },
      {
        onSuccess: () => {
          setNameDraft(null);
          setThemeDraft(null);
          setLogoDraft(undefined);
          toast({ title: b.saved, variant: "success", durationMs: 2500 });
        },
        onError: (mutationError) => {
          setError(apiErrorMessage(mutationError));
          toast({ title: b.error, variant: "error" });
        },
      },
    );
  };

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{b.title}</h3>
        <Badge variant={locked ? "warning" : "success"}>{locked ? b.locked : "Studio"}</Badge>
      </div>
      {compact ? null : (
        <p className="text-muted mt-1.5 text-xs leading-relaxed">{b.description}</p>
      )}
      {locked ? (
        <div className="border-border bg-surface mt-3 rounded-xl border p-3">
          <p className="text-muted text-xs leading-relaxed">{b.lockedHint}</p>
          <Button asChild size="sm" variant="secondary" className="mt-2">
            <Link href="/pricing">{b.upgrade}</Link>
          </Button>
        </div>
      ) : null}
      <form className="mt-3 space-y-3" onSubmit={handleSubmit}>
        <div className="space-y-1.5">
          <Label htmlFor="branding-logo" className="text-muted text-xs">
            {b.logo}
          </Label>
          <div className="flex items-center gap-3">
            <img
              src={logo ?? "/logo-ui-forge.svg"}
              alt={b.preview}
              className="border-border bg-surface size-10 shrink-0 rounded-xl border object-contain p-1.5"
            />
            <div className="min-w-0 flex-1">
              <Input
                id="branding-logo"
                type="file"
                accept="image/png,image/jpeg,image/webp,image/svg+xml"
                onChange={handleLogo}
                disabled={locked}
                className="file:bg-surface-raised file:text-foreground h-auto py-1.5 text-xs file:mr-2 file:rounded-md file:border-0 file:px-2 file:py-1 file:text-xs"
                aria-describedby="branding-logo-hint"
              />
              <p id="branding-logo-hint" className="text-muted mt-1 text-[11px]">
                {b.logoHint}
              </p>
            </div>
          </div>
          {logo && !locked ? (
            <Button type="button" variant="ghost" size="sm" onClick={() => setLogoDraft(null)}>
              {b.removeLogo}
            </Button>
          ) : null}
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="branding-name" className="text-muted text-xs">
            {b.name}
          </Label>
          <Input
            id="branding-name"
            value={name}
            onChange={(event) => setNameDraft(event.target.value)}
            disabled={locked || !workspace}
            autoComplete="organization"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="branding-theme" className="text-muted text-xs">
            {b.theme}
          </Label>
          <select
            id="branding-theme"
            value={theme}
            onChange={(event) => setThemeDraft(event.target.value as ThemePreference)}
            disabled={locked || !workspace}
            className="border-border bg-surface text-foreground focus-visible:border-primary focus-visible:ring-primary/25 h-10 w-full rounded-xl border px-3 text-base focus-visible:ring-2 focus-visible:outline-none disabled:opacity-50 sm:text-sm"
          >
            <option value="dark">{b.themeDark}</option>
            <option value="light">{b.themeLight}</option>
            <option value="system">{b.themeSystem}</option>
          </select>
        </div>
        {error ? (
          <p role="alert" className="text-danger text-xs">
            {error}
          </p>
        ) : null}
        <Button type="submit" size="md" disabled={locked || !workspace || updateBranding.isPending}>
          {updateBranding.isPending ? (
            <>
              <LoaderCircle className="animate-spin motion-reduce:animate-none" />
              {b.saving}
            </>
          ) : (
            b.save
          )}
        </Button>
      </form>
    </div>
  );
}
