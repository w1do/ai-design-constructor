"use client";

import { Check, ChevronDown, CreditCard, LogOut, Settings } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useLogout } from "@/shared/api/hooks/useAuth";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { useCurrentUser } from "@/shared/api/hooks/useAuth";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { initials } from "@/shared/lib/format";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/shared/ui/dropdown-menu";
import { toast } from "@/shared/ui/toast";

export function ProfileMenu({ compact = false }: { compact?: boolean }) {
  const { data: user } = useCurrentUser();
  const logout = useLogout();
  const { workspace, workspaces, switchWorkspace } = useActiveWorkspace();
  const router = useRouter();
  const name = user?.display_name ?? "";
  const avatar = initials(name) || "UF";

  const handleSwitch = (workspaceId: string) => {
    if (workspaceId === workspace?.id) {
      return;
    }
    switchWorkspace(workspaceId);
    toast({ title: ru.profile.workspaceSwitched, variant: "info", durationMs: 2500 });
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        {compact ? (
          <button
            type="button"
            aria-label={ru.profile.workspaceLabel}
            className="bg-primary/20 focus-visible:ring-ring grid size-9 place-items-center rounded-full text-sm font-semibold text-[color:var(--accent-text)] focus-visible:ring-2 focus-visible:outline-none"
          >
            {avatar}
          </button>
        ) : (
          <button
            type="button"
            className="hover:bg-surface-raised focus-visible:ring-ring flex w-full items-center gap-2.5 rounded-xl p-2 text-left transition-colors focus-visible:ring-2 focus-visible:outline-none"
          >
            <span className="bg-primary/20 grid size-9 shrink-0 place-items-center rounded-full text-sm font-semibold text-[color:var(--accent-text)]">
              {avatar}
            </span>
            <span className="min-w-0 flex-1">
              <span className="text-foreground block truncate text-sm font-medium">
                {name || ru.profile.workspaceLabel}
              </span>
              <span className="text-muted block truncate text-[11px]">{workspace?.name ?? ""}</span>
            </span>
            <ChevronDown className="text-muted size-4 shrink-0" />
          </button>
        )}
      </DropdownMenuTrigger>
      <DropdownMenuContent
        side={compact ? "bottom" : "top"}
        align={compact ? "end" : "start"}
        className="w-72"
      >
        <DropdownMenuLabel>{ru.profile.workspaceLabel}</DropdownMenuLabel>
        {workspaces.map((item) => (
          <DropdownMenuItem
            key={item.id}
            onSelect={() => handleSwitch(item.id)}
            aria-current={item.id === workspace?.id ? "true" : undefined}
            className={cn(item.id === workspace?.id && "bg-primary/10")}
          >
            <span className="bg-surface-raised grid size-7 shrink-0 place-items-center rounded-lg text-[11px] font-medium">
              {initials(item.name)}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm">{item.name}</span>
              <span className="text-muted block truncate text-[11px]">
                {item.role ? ru.roles[item.role] : ""}
              </span>
            </span>
            {item.id === workspace?.id ? <Check className="text-primary size-4" /> : null}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/settings">
            <Settings className="text-muted size-4" />
            {ru.profile.settings}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href="/pricing">
            <CreditCard className="text-muted size-4" />
            {ru.profile.pricing}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onSelect={() =>
            logout.mutate(undefined, {
              onSettled: () => router.replace("/login"),
            })
          }
        >
          <LogOut className="text-muted size-4" />
          {ru.profile.logout}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
