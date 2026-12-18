"use client";

import { LoaderCircle } from "lucide-react";
import { useState, type FormEvent } from "react";
import { apiErrorMessage } from "@/shared/api/errors";
import { useCheckLlm, useLlmSettings, useUpdateLlmSettings } from "@/shared/api/hooks/useLlm";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import type { LlmCheckResult } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { formatDateTime } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { toast } from "@/shared/ui/toast";

export function LlmSettingsForm({ compact = false }: { compact?: boolean }) {
  const { activeWorkspaceId } = useActiveWorkspace();
  const settingsQuery = useLlmSettings(activeWorkspaceId);
  const updateSettings = useUpdateLlmSettings(activeWorkspaceId);
  const checkLlm = useCheckLlm(activeWorkspaceId);
  const [baseUrlDraft, setBaseUrlDraft] = useState<string | null>(null);
  const [modelDraft, setModelDraft] = useState<string | null>(null);
  const [keyDraft, setKeyDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [checkResult, setCheckResult] = useState<LlmCheckResult | null>(null);
  const l = ru.workspace.llm;
  const settings = settingsQuery.data;
  const baseUrl = baseUrlDraft ?? settings?.baseUrl ?? "";
  const model = modelDraft ?? settings?.model ?? l.defaultModel;
  const status = checkResult?.status ?? settings?.status ?? "unknown";
  const lastChecked = checkResult?.checkedAt ?? settings?.lastCheckedAt ?? null;
  const statusLabel =
    status === "ok" ? l.statusOk : status === "error" ? l.statusError : l.statusUnknown;
  const statusVariant = status === "ok" ? "success" : status === "error" ? "danger" : "default";

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    try {
      const parsed = new URL(baseUrl.trim());
      if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
        throw new Error("Unsupported protocol");
      }
    } catch {
      setError(l.invalidUrl);
      return;
    }
    if (!model.trim()) {
      setError(l.modelRequired);
      return;
    }
    updateSettings.mutate(
      {
        baseUrl: baseUrl.trim(),
        model: model.trim(),
        apiKey: keyDraft.trim() || undefined,
      },
      {
        onSuccess: () => {
          setBaseUrlDraft(null);
          setModelDraft(null);
          setKeyDraft("");
          setCheckResult(null);
          toast({ title: l.saved, variant: "success", durationMs: 2500 });
        },
        onError: (mutationError) => {
          setError(apiErrorMessage(mutationError));
          toast({ title: l.saveError, variant: "error" });
        },
      },
    );
  };

  const handleCheck = () => {
    setError(null);
    checkLlm.mutate(undefined, {
      onSuccess: (result) => {
        setCheckResult(result);
        toast({
          title: result.status === "ok" ? l.checkOk : l.checkError,
          description: result.message,
          variant: result.status === "ok" ? "success" : "error",
          durationMs: 3000,
        });
      },
      onError: (mutationError) => {
        toast({
          title: l.checkError,
          description: apiErrorMessage(mutationError),
          variant: "error",
        });
      },
    });
  };

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{l.title}</h3>
        <Badge variant={statusVariant}>{statusLabel}</Badge>
      </div>
      {compact ? null : (
        <p className="text-muted mt-1.5 text-xs leading-relaxed">{l.description}</p>
      )}
      <form className="mt-3 space-y-3" onSubmit={handleSave}>
        <div className="space-y-1.5">
          <Label htmlFor="llm-base-url" className="text-muted text-xs">
            {l.baseUrl}
          </Label>
          <Input
            id="llm-base-url"
            value={baseUrl}
            onChange={(event) => {
              setBaseUrlDraft(event.target.value);
              if (error) {
                setError(null);
              }
            }}
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            placeholder="https://opencode.ai/zen/go/v1"
            disabled={!settings}
          />
        </div>
        <div className={compact ? "space-y-1.5" : "grid gap-3 sm:grid-cols-2"}>
          <div className="space-y-1.5">
            <Label htmlFor="llm-model" className="text-muted text-xs">
              {l.model}
            </Label>
            <Input
              id="llm-model"
              value={model}
              onChange={(event) => setModelDraft(event.target.value)}
              autoComplete="off"
              spellCheck={false}
              disabled={!settings}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="llm-api-key" className="text-muted text-xs">
              {l.apiKey}
            </Label>
            <Input
              id="llm-api-key"
              type="password"
              value={keyDraft}
              onChange={(event) => setKeyDraft(event.target.value)}
              placeholder={l.apiKeyPlaceholder}
              autoComplete="new-password"
              disabled={!settings}
            />
          </div>
        </div>
        <p className="text-muted text-[11px] leading-relaxed">
          {settings?.apiKeyMasked ? (
            <>
              {l.apiKeySaved}:{" "}
              <span className="text-foreground font-mono">{settings.apiKeyMasked}</span>.{" "}
            </>
          ) : null}
          {l.maskedHint}
        </p>
        <div className="text-muted flex flex-wrap items-center gap-2 text-[11px]">
          <span>
            {l.provider}: {settings?.provider ?? "OpenCode-Go"}
          </span>
          <span aria-hidden="true">·</span>
          <span>
            {l.lastChecked}: {lastChecked ? formatDateTime(lastChecked) : l.never}
          </span>
        </div>
        {settingsQuery.isError ? (
          <p role="alert" className="text-danger text-xs">
            {ru.states.error}
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="text-danger text-xs">
            {error}
          </p>
        ) : null}
        <div className="flex flex-wrap gap-2">
          <Button
            type="submit"
            size="md"
            disabled={!activeWorkspaceId || !settings || updateSettings.isPending}
          >
            {updateSettings.isPending ? (
              <>
                <LoaderCircle className="animate-spin motion-reduce:animate-none" />
                {l.saving}
              </>
            ) : (
              l.save
            )}
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="md"
            disabled={!settings?.configured || checkLlm.isPending}
            onClick={handleCheck}
          >
            {checkLlm.isPending ? (
              <>
                <LoaderCircle className="animate-spin motion-reduce:animate-none" />
                {l.checking}
              </>
            ) : (
              l.check
            )}
          </Button>
        </div>
      </form>
    </div>
  );
}
