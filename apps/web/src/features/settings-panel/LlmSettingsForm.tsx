"use client";

import { LoaderCircle } from "lucide-react";
import { apiErrorMessage } from "@/shared/api/errors";
import { useCheckLlm, useLlmStatus } from "@/shared/api/hooks/useLlm";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { toast } from "@/shared/ui/toast";

export function LlmSettingsForm({ compact = false }: { compact?: boolean }) {
  const { activeWorkspaceId } = useActiveWorkspace();
  const statusQuery = useLlmStatus();
  const checkLlm = useCheckLlm();
  const l = ru.workspace.llm;
  const result = statusQuery.data;
  const ok = Boolean(result?.ok);
  const statusLabel = ok ? l.statusOk : l.statusError;
  const statusVariant = ok ? "success" : "danger";

  const handleCheck = () => {
    checkLlm.mutate(undefined, {
      onSuccess: (checked) => {
        toast({
          title: checked.ok ? l.checkOk : l.checkError,
          description: `${checked.model} · ${checked.base_url}`,
          variant: checked.ok ? "success" : "error",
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
        <Badge variant={statusVariant}>
          {statusQuery.isLoading ? l.statusUnknown : statusLabel}
        </Badge>
      </div>
      {compact ? null : (
        <p className="text-muted mt-1.5 text-xs leading-relaxed">{l.description}</p>
      )}
      <dl className="mt-3 grid gap-2 text-xs sm:grid-cols-2">
        <div className="border-border bg-surface rounded-xl border px-3 py-2">
          <dt className="text-muted text-[10px]">{l.model}</dt>
          <dd className="mt-0.5 truncate">{result?.model ?? l.defaultModel}</dd>
        </div>
        <div className="border-border bg-surface rounded-xl border px-3 py-2">
          <dt className="text-muted text-[10px]">{l.baseUrl}</dt>
          <dd className="mt-0.5 truncate font-mono text-[10px]">{result?.base_url ?? "—"}</dd>
        </div>
      </dl>
      {statusQuery.isError ? (
        <p role="alert" className="text-danger mt-2 text-xs">
          {apiErrorMessage(statusQuery.error)}
        </p>
      ) : null}
      <div className="mt-3">
        <Button
          type="button"
          variant="secondary"
          size="md"
          disabled={!activeWorkspaceId || checkLlm.isPending || statusQuery.isFetching}
          onClick={handleCheck}
        >
          {checkLlm.isPending || statusQuery.isFetching ? (
            <>
              <LoaderCircle className="animate-spin motion-reduce:animate-none" />
              {l.checking}
            </>
          ) : (
            l.check
          )}
        </Button>
      </div>
    </div>
  );
}
