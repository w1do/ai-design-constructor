import Link from "next/link";
import { ThemeProvider } from "next-themes";
import type { ReactNode } from "react";
import { ThemeToggle } from "@/features/app-shell/ThemeToggle";
import { ru } from "@/shared/config/ru";
import { Badge } from "@/shared/ui/badge";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider
      attribute="class"
      defaultTheme="dark"
      enableSystem={false}
      disableTransitionOnChange
    >
      <div className="relative min-h-dvh overflow-hidden">
        <div
          aria-hidden="true"
          className="bg-primary/20 pointer-events-none absolute -top-44 -left-32 size-[440px] rounded-full blur-3xl"
        />
        <div className="relative mx-auto flex min-h-dvh w-full max-w-6xl flex-col px-4 py-5 sm:px-6">
          <header className="flex items-center justify-between">
            <Link
              href="/"
              className="focus-visible:ring-ring flex items-center gap-2 rounded-lg focus-visible:ring-2 focus-visible:outline-none"
            >
              <img src="/logo-ui-forge.svg" alt="" width={30} height={30} className="size-[30px]" />
              <span className="text-[17px] font-semibold tracking-tight">{ru.appName}</span>
              <Badge variant="primary" className="px-1.5 py-0 text-[10px]">
                {ru.beta}
              </Badge>
            </Link>
            <ThemeToggle />
          </header>
          <main id="main" className="flex flex-1 items-center justify-center py-8">
            {children}
          </main>
        </div>
      </div>
    </ThemeProvider>
  );
}
