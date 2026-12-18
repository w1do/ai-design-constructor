"use client";

import { CircleHelp } from "lucide-react";
import { useState } from "react";
import { ru } from "@/shared/config/ru";
import { Button } from "@/shared/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/shared/ui/dialog";

export function HelpDialog() {
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" className="hidden md:inline-flex">
          <CircleHelp className="size-4" />
          {ru.topbar.help}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>{ru.help.title}</DialogTitle>
        <DialogDescription>{ru.help.description}</DialogDescription>
        <div className="mt-4 space-y-4">
          <h3 className="text-sm font-semibold">{ru.help.shortcutsTitle}</h3>
          <dl className="grid gap-2">
            {ru.help.shortcuts.map((item) => (
              <div key={item.keys} className="flex items-center justify-between gap-4 text-sm">
                <dt className="text-muted">{item.text}</dt>
                <dd>
                  <kbd className="border-border bg-surface-raised rounded-md border px-2 py-0.5 text-xs whitespace-nowrap">
                    {item.keys}
                  </kbd>
                </dd>
              </div>
            ))}
          </dl>
          <div>
            <h3 className="text-sm font-semibold">{ru.help.flowTitle}</h3>
            <p className="text-muted mt-1.5 text-sm leading-relaxed">{ru.help.flowText}</p>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
