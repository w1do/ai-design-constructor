"use client";

import { ArrowLeft, Mail, Users } from "lucide-react";
import Link from "next/link";
import { useCurrentUser } from "@/shared/api/hooks/useAuth";
import {
  useActiveWorkspace,
  useInvitations,
  useMembers,
  useUpdateMemberRole,
} from "@/shared/api/hooks/useWorkspaces";
import type { WorkspaceRole } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { Badge } from "@/shared/ui/badge";
import { Card } from "@/shared/ui/card";
import { Skeleton } from "@/shared/ui/skeleton";
import { toast } from "@/shared/ui/toast";
import { InviteDialog } from "./InviteDialog";
import { MembersList } from "./MembersList";

export function WorkspaceView() {
  const { activeWorkspaceId, workspace } = useActiveWorkspace();
  const membersQuery = useMembers(activeWorkspaceId);
  const canManage = workspace?.role === "admin";
  const invitationsQuery = useInvitations(activeWorkspaceId, canManage);
  const userQuery = useCurrentUser();
  const updateRole = useUpdateMemberRole(activeWorkspaceId);
  const m = ru.workspace.members;
  const w = ru.workspace.workspacePage;
  const handleRoleChange = (userId: string, role: WorkspaceRole) => {
    updateRole.mutate(
      { userId, role },
      {
        onSuccess: () => toast({ title: m.roleChanged, variant: "success", durationMs: 2000 }),
        onError: () => toast({ title: m.roleError, variant: "error" }),
      },
    );
  };

  return (
    <div className="space-y-4">
      <div>
        <Link
          href="/settings"
          className="text-muted hover:text-foreground focus-visible:ring-ring inline-flex items-center gap-1.5 rounded text-xs focus-visible:ring-2 focus-visible:outline-none"
        >
          <ArrowLeft className="size-3.5" />
          {w.back}
        </Link>
        <h1 className="text-fluid-title mt-2 font-semibold">{w.title}</h1>
        <p className="text-muted mt-1.5 max-w-2xl text-sm leading-relaxed">{w.description}</p>
        {workspace ? (
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Badge variant="primary">{workspace.name}</Badge>
            <Badge>{workspace.role ? ru.roles[workspace.role] : ""}</Badge>
          </div>
        ) : null}
      </div>
      {workspace && !canManage ? (
        <p
          role="status"
          className="border-border bg-surface text-muted rounded-xl border px-3 py-2 text-xs leading-relaxed"
        >
          {workspace.role === "viewer" ? m.readonly : m.adminOnly}
        </p>
      ) : null}
      <Card className="p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="bg-primary/15 grid size-9 place-items-center rounded-xl text-[color:var(--accent-text)]">
              <Users className="size-[18px]" />
            </span>
            <h2 className="text-sm font-semibold">{m.title}</h2>
          </div>
          {canManage && activeWorkspaceId ? <InviteDialog workspaceId={activeWorkspaceId} /> : null}
        </div>
        <div className="mt-3">
          {membersQuery.isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : membersQuery.isError ? (
            <p role="alert" className="text-danger text-sm">
              {ru.states.error}
            </p>
          ) : (
            <MembersList
              members={membersQuery.data ?? []}
              canManage={canManage}
              currentUserId={userQuery.data?.id}
              onChangeRole={handleRoleChange}
            />
          )}
        </div>
      </Card>
      {canManage ? (
        <Card className="p-4 sm:p-5">
          <div className="flex items-center gap-2">
            <span className="bg-primary/15 grid size-9 place-items-center rounded-xl text-[color:var(--accent-text)]">
              <Mail className="size-[18px]" />
            </span>
            <h2 className="text-sm font-semibold">{m.invitationsTitle}</h2>
          </div>
          <div className="mt-3">
            {invitationsQuery.isLoading ? (
              <Skeleton className="h-10 w-full" />
            ) : (invitationsQuery.data ?? []).length === 0 ? (
              <p className="text-muted text-sm">{m.invitationsEmpty}</p>
            ) : (
              <ul className="divide-border divide-y">
                {invitationsQuery.data?.map((invitation) => (
                  <li
                    key={invitation.id}
                    className="flex flex-wrap items-center gap-2 py-3 text-sm"
                  >
                    <span className="min-w-0 flex-1 truncate">{invitation.email}</span>
                    <Badge>{ru.roles[invitation.role]}</Badge>
                    <Badge variant={invitation.expired ? "danger" : "warning"}>
                      {invitation.expired ? m.invitationExpired : m.invitationPending}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      ) : null}
    </div>
  );
}
