import { CheckCircle2 } from "lucide-react";
import type { ReactNode } from "react";
import { ru } from "@/shared/config/ru";

interface AuthPanelProps {
  title: string;
  subtitle: string;
  children: ReactNode;
}

export function AuthPanel({ title, subtitle, children }: AuthPanelProps) {
  const a = ru.pages.auth;
  const points = [a.sidePoint1, a.sidePoint2, a.sidePoint3];
  return (
    <div className="grid w-full max-w-4xl items-center gap-8 lg:grid-cols-[1.05fr_0.95fr]">
      <section className="hidden lg:block" aria-label={a.sideTitle}>
        <span className="border-primary/40 bg-primary/15 inline-flex rounded-full border px-3 py-1 text-xs font-medium text-[color:var(--accent-text)]">
          {ru.tagline}
        </span>
        <p className="text-fluid-hero mt-4 font-semibold tracking-tight">{a.sideTitle}</p>
        <p className="text-muted mt-4 max-w-md text-base leading-relaxed">{a.sideText}</p>
        <ul className="mt-6 space-y-3 text-sm">
          {points.map((point) => (
            <li key={point} className="flex items-center gap-2.5">
              <CheckCircle2 className="text-success size-4 shrink-0" />
              {point}
            </li>
          ))}
        </ul>
      </section>
      <section className="surface-card w-full p-6 sm:p-7">
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        <p className="text-muted mt-1.5 text-sm">{subtitle}</p>
        {children}
      </section>
    </div>
  );
}
