"use client";

import type { Membership, WorkspaceRole } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { formatDate, initials } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/badge";

const roles: WorkspaceRole[] = ["admin", "editor", "viewer"];

interface MembersListProps {
  members: Membership[];
  canManage: boolean;
  currentUserId: string | undefined;
  onChangeRole: (membershipId: string, role: WorkspaceRole) => void;
}

export function MembersList({ members, canManage, currentUserId, onChangeRole }: MembersListProps) {
  const m = ru.workspace.members;
  return (
    <ul className="divide-border divide-y">
      {members.map((member) => (
        <li key={member.id} className="flex flex-wrap items-center gap-3 py-3">
          <span className="bg-primary/15 grid size-9 shrink-0 place-items-center rounded-full text-xs font-semibold text-[color:var(--accent-text)]">
            {initials(member.name)}
          </span>
          <div className="min-w-0 flex-1">
            <p className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
              <span className="truncate">{member.name}</span>
              {member.userId === currentUserId ? (
                <span className="text-muted text-[11px] font-normal">({m.you})</span>
              ) : null}
            </p>
            <p className="text-muted truncate text-xs">
              {member.email} · {m.tableJoined}: {formatDate(member.joinedAt)}
            </p>
          </div>
          {canManage ? (
            <select
              aria-label={`${m.tableRole}: ${member.name}`}
              value={member.role}
              onChange={(event) => onChangeRole(member.id, event.target.value as WorkspaceRole)}
              className="border-border bg-surface text-foreground focus-visible:border-primary focus-visible:ring-primary/25 h-9 rounded-xl border px-2 text-xs focus-visible:ring-2 focus-visible:outline-none"
            >
              {roles.map((role) => (
                <option key={role} value={role}>
                  {ru.roles[role]}
                </option>
              ))}
            </select>
          ) : (
            <Badge>{ru.roles[member.role]}</Badge>
          )}
        </li>
      ))}
    </ul>
  );
}
