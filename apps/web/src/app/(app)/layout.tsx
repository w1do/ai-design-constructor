import type { ReactNode } from "react";
import { AppShell } from "@/features/app-shell/AppShell";
import { AuthGate } from "@/features/auth/AuthGate";
import { Providers } from "@/app/providers";

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <Providers>
      <AuthGate>
        <AppShell>{children}</AppShell>
      </AuthGate>
    </Providers>
  );
}
