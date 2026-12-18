"use client";

import { LoaderCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { apiErrorCode } from "@/shared/api/errors";
import { useCurrentUser } from "@/shared/api/hooks/useAuth";
import { ru } from "@/shared/config/ru";
import { Button } from "@/shared/ui/button";

export function AuthGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const userQuery = useCurrentUser();
  const code = apiErrorCode(userQuery.error);
  const unauthorized =
    userQuery.isError && (code === "unauthorized" || code === "invalid_refresh_token");

  useEffect(() => {
    const handleUnauthorized = () => {
      router.replace("/login");
    };
    window.addEventListener("uiforge:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("uiforge:unauthorized", handleUnauthorized);
  }, [router]);

  useEffect(() => {
    if (unauthorized) {
      router.replace("/login");
    }
  }, [unauthorized, router]);

  if (userQuery.isLoading) {
    return (
      <div className="grid min-h-dvh place-items-center">
        <p className="text-muted flex items-center gap-2 text-sm">
          <LoaderCircle className="size-4 animate-spin motion-reduce:animate-none" />
          {ru.states.loading}
        </p>
      </div>
    );
  }

  if (unauthorized) {
    return null;
  }

  if (userQuery.isError || !userQuery.data) {
    return (
      <div className="grid min-h-dvh place-items-center px-4">
        <div className="surface-card max-w-sm p-6 text-center">
          <p className="text-sm font-medium">{ru.states.error}</p>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="mt-3"
            onClick={() => void userQuery.refetch()}
          >
            {ru.states.retry}
          </Button>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
