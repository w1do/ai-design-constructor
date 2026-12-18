"use client";

import { ArrowRight, Bot, Code2, Sparkles, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useLlmSettings } from "@/shared/api/hooks/useLlm";
import { useActiveWorkspace } from "@/shared/api/hooks/useWorkspaces";
import { ru } from "@/shared/config/ru";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";

interface AgentCard {
  id: string;
  icon: LucideIcon;
  title: string;
  description: string;
  features: string[];
}

export function AgentsView() {
  const { activeWorkspaceId } = useActiveWorkspace();
  const llmQuery = useLlmSettings(activeWorkspaceId);
  const a = ru.pages.agents;
  const connected = Boolean(llmQuery.data?.configured);
  const agents: AgentCard[] = [
    {
      id: "designer",
      icon: Sparkles,
      title: a.designerTitle,
      description: a.designerDescription,
      features: [a.designerFeature1, a.designerFeature2, a.designerFeature3],
    },
    {
      id: "code",
      icon: Code2,
      title: a.codeTitle,
      description: a.codeDescription,
      features: [a.codeFeature1, a.codeFeature2, a.codeFeature3],
    },
  ];
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-fluid-title font-semibold">{a.title}</h1>
        <p className="text-muted mt-1.5 max-w-2xl text-sm leading-relaxed">{a.description}</p>
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        {agents.map((agent) => {
          const Icon = agent.icon;
          return (
            <Card key={agent.id} className="flex flex-col gap-3 p-5">
              <div className="flex items-start justify-between gap-2">
                <span className="bg-primary/15 grid size-10 place-items-center rounded-xl text-[color:var(--accent-text)]">
                  <Icon className="size-5" />
                </span>
                <Badge variant={connected ? "success" : "default"}>
                  {connected ? a.connected : a.notConnected}
                </Badge>
              </div>
              <div>
                <h2 className="text-base font-semibold">{agent.title}</h2>
                <p className="text-muted mt-1.5 text-sm leading-relaxed">{agent.description}</p>
              </div>
              <ul className="mt-1 space-y-2 text-sm">
                {agent.features.map((feature) => (
                  <li key={feature} className="flex items-start gap-2">
                    <span
                      aria-hidden="true"
                      className="bg-primary mt-2 size-1.5 shrink-0 rounded-full"
                    />
                    {feature}
                  </li>
                ))}
              </ul>
            </Card>
          );
        })}
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold">{a.statusTitle}</h2>
            <Badge variant={connected ? "success" : "warning"}>
              {llmQuery.data?.model ?? ru.workspace.llm.defaultModel}
            </Badge>
          </div>
          <p className="text-muted mt-1.5 text-sm leading-relaxed">{a.statusText}</p>
          <Button asChild variant="secondary" className="mt-3">
            <Link href="/settings">
              {a.configure}
              <ArrowRight className="size-4" />
            </Link>
          </Button>
        </Card>
        <Card className="p-5">
          <div className="flex items-center gap-2">
            <Bot className="size-5 text-[color:var(--accent-text)]" />
            <h2 className="text-sm font-semibold">{a.connect}</h2>
          </div>
          <p className="text-muted mt-2 text-sm leading-relaxed">{a.connectHint}</p>
          <Button asChild className="mt-3">
            <Link href="/">
              {ru.nav.home}
              <ArrowRight className="size-4" />
            </Link>
          </Button>
        </Card>
      </div>
    </div>
  );
}
