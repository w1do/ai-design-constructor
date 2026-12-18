import type { ComponentProps } from "react";
import { cn } from "@/shared/lib/cn";

export function Textarea({ className, ...props }: ComponentProps<"textarea">) {
  return (
    <textarea
      className={cn(
        "border-border bg-surface text-foreground placeholder:text-muted focus-visible:border-primary focus-visible:ring-primary/25 flex min-h-24 w-full resize-none rounded-xl border px-3 py-2.5 text-base leading-relaxed transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-50 sm:text-sm",
        className,
      )}
      {...props}
    />
  );
}
