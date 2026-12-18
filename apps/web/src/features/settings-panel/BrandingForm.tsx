"use client";

import { LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState, type ChangeEvent, type FormEvent } from "react";
import { apiErrorMessage, isUpgradeError } from "@/shared/api/errors";
import { useSubscription } from "@/shared/api/hooks/useBilling";
import {
  useActiveWorkspace,
  useBranding,
  useBrandingLogo,
  useUpdateBranding,
  useUploadLogo,
} from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { toast } from "@/shared/ui/toast";
import { UpgradeNotice } from "@/shared/ui/upgrade-notice";

const allowedLogoTypes = ["image/png", "image/webp", "image/svg+xml"];
const maxLogoBytes = 1024 * 1024;
const themeKeys = ["primary", "background", "surface", "text"] as const;
type ThemeKey = (typeof themeKeys)[number];
const themeDefaults: Record<ThemeKey, string> = {
  primary: "#6D4DFF",
  background: "#0B0B12",
  surface: "#14141F",
  text: "#F4F4FA",
};

export function BrandingForm({ compact = false }: { compact?: boolean }) {
  const { activeWorkspaceId, workspace } = useActiveWorkspace();
  const brandingQuery = useBranding(activeWorkspaceId);
  const subscriptionQuery = useSubscription(activeWorkspaceId);
  const branding = brandingQuery.data;
  const logoQuery = useBrandingLogo(activeWorkspaceId, Boolean(branding?.logo_url));
  const updateBranding = useUpdateBranding(activeWorkspaceId);
  const uploadLogo = useUploadLogo(activeWorkspaceId);
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  const [themeDraft, setThemeDraft] = useState<Record<ThemeKey, string> | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [upgrade, setUpgrade] = useState(false);
  const [pending, setPending] = useState(false);
  const b = ru.workspace.branding;
  const available = Boolean(
    subscriptionQuery.data?.white_label_available ?? branding?.white_label_available,
  );
  const name = nameDraft ?? branding?.display_name ?? workspace?.name ?? "";
  const theme =
    themeDraft ??
    ({
      primary: branding?.theme.primary ?? themeDefaults.primary,
      background: branding?.theme.background ?? themeDefaults.background,
      surface: branding?.theme.surface ?? themeDefaults.surface,
      text: branding?.theme.text ?? themeDefaults.text,
    } as Record<ThemeKey, string>);
  const themeLabels: Record<ThemeKey, string> = {
    primary: b.themePrimary,
    background: b.themeBackground,
    surface: b.themeSurface,
    text: b.themeText,
  };
  const existingLogoUrl = useMemo(
    () => (logoQuery.data ? URL.createObjectURL(logoQuery.data) : null),
    [logoQuery.data],
  );
  const selectedPreview = useMemo(
    () => (selectedFile ? URL.createObjectURL(selectedFile) : null),
    [selectedFile],
  );
  const logoPreview = selectedPreview ?? existingLogoUrl ?? "/logo-ui-forge.svg";

  useEffect(() => {
    return () => {
      if (existingLogoUrl) {
        URL.revokeObjectURL(existingLogoUrl);
      }
    };
  }, [existingLogoUrl]);

  useEffect(() => {
    return () => {
      if (selectedPreview) {
        URL.revokeObjectURL(selectedPreview);
      }
    };
  }, [selectedPreview]);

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
    setSelectedFile(file);
    setError(null);
    setUpgrade(false);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed.length < 1 || trimmed.length > 120) {
      setError(b.nameRequired);
      return;
    }
    setError(null);
    setUpgrade(false);
    setPending(true);
    try {
      if (selectedFile) {
        await uploadLogo.mutateAsync(selectedFile);
        setSelectedFile(null);
      }
      await updateBranding.mutateAsync({ display_name: trimmed, theme });
      setNameDraft(null);
      setThemeDraft(null);
      toast({ title: b.saved, variant: "success", durationMs: 2500 });
    } catch (mutationError) {
      if (isUpgradeError(mutationError)) {
        setUpgrade(true);
      }
      setError(apiErrorMessage(mutationError));
      toast({ title: b.error, variant: "error" });
    } finally {
      setPending(false);
    }
  };

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{b.title}</h3>
        <Badge variant={available ? "success" : "warning"}>{available ? "Studio" : b.locked}</Badge>
      </div>
      {compact ? null : (
        <p className="text-muted mt-1.5 text-xs leading-relaxed">{b.description}</p>
      )}
      {!available ? (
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
              src={logoPreview}
              alt={b.preview}
              className="border-border bg-surface size-10 shrink-0 rounded-xl border object-contain p-1.5"
            />
            <div className="min-w-0 flex-1">
              <Input
                id="branding-logo"
                type="file"
                accept="image/png,image/webp,image/svg+xml"
                onChange={handleLogo}
                disabled={!branding}
                className="file:bg-surface-raised file:text-foreground h-auto py-1.5 text-xs file:mr-2 file:rounded-md file:border-0 file:px-2 file:py-1 file:text-xs"
                aria-describedby="branding-logo-hint"
              />
              <p id="branding-logo-hint" className="text-muted mt-1 text-[11px]">
                {b.logoHint}
              </p>
            </div>
          </div>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="branding-name" className="text-muted text-xs">
            {b.name}
          </Label>
          <Input
            id="branding-name"
            value={name}
            onChange={(event) => setNameDraft(event.target.value)}
            disabled={!branding}
            autoComplete="organization"
          />
        </div>
        <div className="space-y-1.5">
          <p className="text-muted text-xs">{b.theme}</p>
          <div className="grid gap-3 sm:grid-cols-2">
            {themeKeys.map((key) => (
              <div key={key} className="space-y-1">
                <Label htmlFor={`branding-theme-${key}`} className="text-muted text-[11px]">
                  {themeLabels[key]}
                </Label>
                <div className="flex items-center gap-2">
                  <span
                    aria-hidden="true"
                    className="border-border size-8 shrink-0 rounded-lg border"
                    style={{ backgroundColor: theme[key] }}
                  />
                  <Input
                    id={`branding-theme-${key}`}
                    value={theme[key]}
                    onChange={(event) =>
                      setThemeDraft({ ...theme, [key]: event.target.value.trim() })
                    }
                    disabled={!branding}
                    spellCheck={false}
                    autoComplete="off"
                    className="h-9 font-mono text-xs"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
        {upgrade ? (
          <UpgradeNotice title={b.locked} message={b.lockedHint} />
        ) : error ? (
          <p role="alert" className="text-danger text-xs">
            {error}
          </p>
        ) : null}
        {brandingQuery.isError ? (
          <p role="alert" className="text-danger text-xs">
            {ru.states.error}
          </p>
        ) : null}
        <Button type="submit" size="md" disabled={!branding || pending}>
          {pending ? (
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
