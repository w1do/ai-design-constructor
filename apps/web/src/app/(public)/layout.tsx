import { ThemeProvider } from "next-themes";
import type { ReactNode } from "react";
import { PublicHeader } from "@/features/app-shell/PublicHeader";
import { ru } from "@/shared/config/ru";

export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider
      attribute="class"
      defaultTheme="dark"
      enableSystem={false}
      disableTransitionOnChange
    >
      <div className="min-h-dvh">
        <a
          href="#main"
          className="focus:bg-primary focus:text-primary-foreground sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[100] focus:rounded-lg focus:px-3 focus:py-2 focus:text-sm"
        >
          {ru.actions.skipToContent}
        </a>
        <PublicHeader />
        <main id="main" className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6">
          {children}
        </main>
      </div>
    </ThemeProvider>
  );
}
