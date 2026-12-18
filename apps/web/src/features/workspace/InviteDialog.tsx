"use client";

import { LoaderCircle, UserPlus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { apiErrorMessage } from "@/shared/api/errors";
import { useInviteMember } from "@/shared/api/hooks/useWorkspaces";
import type { WorkspaceRole } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import { Button } from "@/shared/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/shared/ui/dialog";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { toast } from "@/shared/ui/toast";

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const roles: WorkspaceRole[] = ["admin", "editor", "viewer"];

export function InviteDialog({ workspaceId }: { workspaceId: string }) {
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<WorkspaceRole>("editor");
  const [error, setError] = useState<string | null>(null);
  const invite = useInviteMember(workspaceId);
  const i = ru.workspace.invite;
  const hints: Record<WorkspaceRole, string> = {
    admin: i.roleHints.admin,
    editor: i.roleHints.editor,
    viewer: i.roleHints.viewer,
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!emailPattern.test(email.trim())) {
      setError(i.invalidEmail);
      return;
    }
    invite.mutate(
      { email: email.trim(), role },
      {
        onSuccess: () => {
          toast({
            title: i.success,
            description: email.trim(),
            variant: "success",
            durationMs: 2500,
          });
          setEmail("");
          setRole("editor");
          setOpen(false);
        },
        onError: (mutationError) => setError(apiErrorMessage(mutationError)),
      },
    );
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) {
          setError(null);
        }
      }}
    >
      <DialogTrigger asChild>
        <Button>
          <UserPlus className="size-4" />
          {ru.workspace.members.invite}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>{i.title}</DialogTitle>
        <DialogDescription>{i.description}</DialogDescription>
        <form className="mt-4 space-y-4" onSubmit={submit} noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="invite-email">{i.email}</Label>
            <Input
              id="invite-email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder={i.emailPlaceholder}
              autoComplete="off"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="invite-role">{i.role}</Label>
            <select
              id="invite-role"
              value={role}
              onChange={(event) => setRole(event.target.value as WorkspaceRole)}
              className="border-border bg-surface text-foreground focus-visible:border-primary focus-visible:ring-primary/25 h-10 w-full rounded-xl border px-3 text-base focus-visible:ring-2 focus-visible:outline-none sm:text-sm"
            >
              {roles.map((item) => (
                <option key={item} value={item}>
                  {ru.roles[item]}
                </option>
              ))}
            </select>
            <p className="text-muted text-xs leading-relaxed">{hints[role]}</p>
          </div>
          {error ? (
            <p role="alert" className="text-danger text-sm">
              {error}
            </p>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setOpen(false)}
              disabled={invite.isPending}
            >
              {ru.actions.cancel}
            </Button>
            <Button type="submit" disabled={invite.isPending}>
              {invite.isPending ? (
                <>
                  <LoaderCircle className="animate-spin motion-reduce:animate-none" />
                  {i.submitting}
                </>
              ) : (
                i.submit
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
