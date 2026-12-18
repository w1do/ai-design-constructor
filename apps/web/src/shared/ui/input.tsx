import type { ComponentProps } from "react";
import { cn } from "@/shared/lib/cn";

export function Input({ className, type = "text", ...props }: ComponentProps<"input">) {
  return (
    <input
      type={type}
      className={cn(
        "border-border bg-surface text-foreground placeholder:text-muted focus-visible:border-primary focus-visible:ring-primary/25 flex h-10 w-full min-w-0 rounded-xl border px-3 text-base transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-50 sm:text-sm",
        className,
      )}
      {...props}
    />
  );
}
