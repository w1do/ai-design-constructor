"use client";

import { CircleAlert, CircleCheck, Info, X } from "lucide-react";
import type { ReactNode } from "react";
import { create } from "zustand";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";

export type ToastVariant = "success" | "error" | "info";

export interface ToastInput {
  title: string;
  description?: string;
  variant?: ToastVariant;
  action?: ReactNode;
  durationMs?: number;
}

interface ToastRecord extends ToastInput {
  id: number;
}

interface ToastState {
  toasts: ToastRecord[];
  push: (input: ToastInput) => number;
  dismiss: (id: number) => void;
}

let nextToastId = 0;

export const useToastStore = create<ToastState>((set, get) => ({
  toasts: [],
  push: (input) => {
    nextToastId += 1;
    const id = nextToastId;
    const duration = input.durationMs ?? 6000;
    set({ toasts: [...get().toasts, { ...input, id }] });
    if (duration > 0) {
      setTimeout(() => {
        get().dismiss(id);
      }, duration);
    }
    return id;
  },
  dismiss: (id) => {
    set({ toasts: get().toasts.filter((toast) => toast.id !== id) });
  },
}));

export function toast(input: ToastInput): number {
  return useToastStore.getState().push(input);
}

const variantIcon = {
  success: CircleCheck,
  error: CircleAlert,
  info: Info,
};

const variantStyle: Record<ToastVariant, string> = {
  success: "border-success/40",
  error: "border-danger/40",
  info: "border-border",
};

const variantIconStyle: Record<ToastVariant, string> = {
  success: "bg-success/15 text-success",
  error: "bg-danger/15 text-danger",
  info: "bg-primary/15 text-[color:var(--accent-text)]",
};

export function Toaster() {
  const toasts = useToastStore((state) => state.toasts);
  const dismiss = useToastStore((state) => state.dismiss);
  if (toasts.length === 0) {
    return null;
  }
  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed right-4 bottom-20 z-[80] flex w-[min(380px,calc(100vw-2rem))] flex-col gap-3 lg:bottom-4"
    >
      {toasts.map((item) => {
        const variant = item.variant ?? "info";
        const Icon = variantIcon[variant];
        return (
          <div
            key={item.id}
            role="status"
            className={cn(
              "toast-enter bg-card pointer-events-auto flex items-start gap-3 rounded-2xl border p-4 shadow-2xl",
              variantStyle[variant],
            )}
          >
            <span
              className={cn(
                "mt-0.5 grid size-7 shrink-0 place-items-center rounded-full",
                variantIconStyle[variant],
              )}
            >
              <Icon className="size-4" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-foreground text-sm font-medium">{item.title}</p>
              {item.description ? (
                <p className="text-muted mt-0.5 text-xs leading-relaxed">{item.description}</p>
              ) : null}
              {item.action ? <div className="mt-1.5">{item.action}</div> : null}
            </div>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label={ru.studio.side.toastClose}
              className="text-muted hover:bg-surface-raised hover:text-foreground focus-visible:ring-ring rounded-md p-1 transition-colors focus-visible:ring-2 focus-visible:outline-none"
            >
              <X className="size-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
