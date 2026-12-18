import Link from "next/link";
import { ru } from "@/shared/config/ru";
import { Button } from "@/shared/ui/button";

export default function NotFoundPage() {
  return (
    <main className="grid min-h-dvh place-items-center px-6 py-16">
      <div className="surface-card max-w-lg p-8 text-center">
        <p className="text-xs font-medium tracking-wide text-[color:var(--accent-text)] uppercase">
          404
        </p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">{ru.notFound.title}</h1>
        <p className="text-muted mt-3 text-sm leading-relaxed">{ru.notFound.text}</p>
        <Button asChild className="mt-5">
          <Link href="/">{ru.actions.toHome}</Link>
        </Button>
      </div>
    </main>
  );
}
