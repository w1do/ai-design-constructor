import type { ComponentProps } from "react";
import { cn } from "@/shared/lib/cn";

export function Separator({ className, ...props }: ComponentProps<"div">) {
  return <div role="separator" className={cn("bg-border h-px w-full", className)} {...props} />;
}
