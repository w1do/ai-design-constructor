import Link from "next/link";
import { ru } from "@/shared/config/ru";
import { Button } from "./button";

interface UpgradeNoticeProps {
  title: string;
  message: string;
  className?: string;
}

export function UpgradeNotice({ title, message, className }: UpgradeNoticeProps) {
  return (
    <div
      role="alert"
      className={`border-warning/40 bg-warning/10 rounded-xl border p-3 text-xs ${className ?? ""}`}
    >
      <p className="text-foreground font-medium">{title}</p>
      <p className="text-muted mt-1 leading-relaxed">{message}</p>
      <Button asChild size="sm" className="mt-2">
        <Link href="/pricing">{ru.studio.generation.upgrade}</Link>
      </Button>
    </div>
  );
}
