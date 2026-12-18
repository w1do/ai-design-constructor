import type { ReactNode } from "react";
import { AppShell } from "@/features/app-shell/AppShell";
import { Providers } from "@/app/providers";

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <Providers>
      <AppShell>{children}</AppShell>
    </Providers>
  );
}
