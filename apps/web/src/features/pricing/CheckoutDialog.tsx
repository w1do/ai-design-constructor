"use client";

import { LoaderCircle } from "lucide-react";
import { useState, type FormEvent } from "react";
import { apiErrorMessage } from "@/shared/api/errors";
import { useCheckout } from "@/shared/api/hooks/useBilling";
import type { BillingPeriod, Plan } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { formatPrice } from "@/shared/lib/format";
import { Button } from "@/shared/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/shared/ui/dialog";
import { toast } from "@/shared/ui/toast";

interface CheckoutDialogProps {
  plan: Plan | null;
  period: BillingPeriod;
  workspaceId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function CheckoutDialog({
  plan,
  period,
  workspaceId,
  open,
  onOpenChange,
}: CheckoutDialogProps) {
  const [simulateFailure, setSimulateFailure] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const checkout = useCheckout(workspaceId);
  const p = ru.pages.pricing;
  if (!plan) {
    return null;
  }
  const total = period === "month" ? plan.monthlyPriceMinor : plan.yearlyPriceMinor;
  const handleOpenChange = (next: boolean) => {
    if (!next) {
      setError(null);
      setSimulateFailure(false);
    }
    onOpenChange(next);
  };
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    checkout.mutate(
      { plan: plan.code, period, simulateFailure },
      {
        onSuccess: () => {
          toast({
            title: p.checkoutSuccess,
            description: `${plan.name}: ${p.checkoutSuccessText}`,
            variant: "success",
            durationMs: 4000,
          });
          setSimulateFailure(false);
          onOpenChange(false);
        },
        onError: (mutationError) => setError(apiErrorMessage(mutationError)),
      },
    );
  };
  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogTitle>{p.checkoutTitle}</DialogTitle>
        <DialogDescription>{p.checkoutDescription}</DialogDescription>
        <form className="mt-4 space-y-4" onSubmit={submit}>
          <dl className="border-border bg-surface space-y-2 rounded-xl border p-3 text-sm">
            <div className="flex items-center justify-between gap-3">
              <dt className="text-muted">{p.checkoutPlan}</dt>
              <dd className="font-medium">{plan.name}</dd>
            </div>
            <div className="flex items-center justify-between gap-3">
              <dt className="text-muted">{p.checkoutPeriod}</dt>
              <dd>{period === "month" ? p.periodMonth : p.periodYear}</dd>
            </div>
            <div className="border-border flex items-center justify-between gap-3 border-t pt-2">
              <dt className="text-muted">{p.checkoutTotal}</dt>
              <dd className="text-base font-semibold">{formatPrice(total, plan.currency)}</dd>
            </div>
          </dl>
          <label className="border-border bg-surface/60 text-muted flex items-start gap-2.5 rounded-xl border border-dashed p-3 text-xs">
            <input
              type="checkbox"
              checked={simulateFailure}
              onChange={(event) => setSimulateFailure(event.target.checked)}
              className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
            />
            <span>
              <span className="text-foreground block font-medium">{p.checkoutFailure}</span>
              <span className="mt-0.5 block leading-relaxed">{p.checkoutFailureHint}</span>
            </span>
          </label>
          {error ? (
            <div
              role="alert"
              className="border-danger/40 bg-danger/10 rounded-xl border p-3 text-xs"
            >
              <p className="text-danger font-medium">{p.checkoutErrorTitle}</p>
              <p className="text-muted mt-1 leading-relaxed">
                {error}. {p.checkoutErrorText}
              </p>
            </div>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => handleOpenChange(false)}
              disabled={checkout.isPending}
            >
              {ru.actions.cancel}
            </Button>
            <Button type="submit" disabled={checkout.isPending}>
              {checkout.isPending ? (
                <>
                  <LoaderCircle className="animate-spin motion-reduce:animate-none" />
                  {p.checkoutPaying}
                </>
              ) : (
                p.checkoutPay
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
