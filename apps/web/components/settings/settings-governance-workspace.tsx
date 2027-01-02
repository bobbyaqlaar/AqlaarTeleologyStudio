"use client";

import Link from "next/link";
import { ArrowRight, Cable, History, Server, Shield, Users } from "lucide-react";
import { AgentSchedulePanel } from "@/components/engagements/agent-schedule-panel";
import { EngagementConfigPanel } from "@/components/engagements/engagement-config-panel";
import { EngagementExportsCard } from "@/components/engagements/engagement-exports-card";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { Engagement } from "@/lib/types";
import { cn } from "@/lib/utils";

interface SettingsGovernanceWorkspaceProps {
  engagement: Engagement;
}

/** Quiet operational & governance surface moved off Overview and out of the 7-step wizard. */
export function SettingsGovernanceWorkspace({
  engagement,
}: SettingsGovernanceWorkspaceProps): React.ReactNode {
  const activeStreams = engagement.valueStreams.filter(
    (stream) => stream.enabled ?? true,
  );

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Users className="size-4 text-primary" aria-hidden />
              People
            </CardTitle>
            <CardDescription>
              See who is on this engagement. Consultants add people and set their
              role and function units.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              href={`/engagements/${engagement.id}/people`}
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-2",
              )}
            >
              Open people
              <ArrowRight className="size-4" aria-hidden />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Server className="size-4 text-primary" aria-hidden />
              Applications and platforms
            </CardTitle>
            <CardDescription>
              See what the client runs and what it runs on, who owns it, and how
              old it is. Consultants keep both lists.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Link
              href={`/engagements/${engagement.id}/applications`}
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-2",
              )}
            >
              Open applications
              <ArrowRight className="size-4" aria-hidden />
            </Link>
            <Link
              href={`/engagements/${engagement.id}/platforms`}
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-2",
              )}
            >
              Open platforms
              <ArrowRight className="size-4" aria-hidden />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Cable className="size-4 text-primary" aria-hidden />
              Enterprise connectors
            </CardTitle>
            <CardDescription>
              Connect Salesforce or Jira, map fields, and preview enterprise data imports.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              href={`/engagements/${engagement.id}/connectors`}
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-2",
              )}
            >
              Manage connectors
              <ArrowRight className="size-4" aria-hidden />
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <History className="size-4 text-primary" aria-hidden />
              Audit trail & governance log
            </CardTitle>
            <CardDescription>
              Review every recorded scope, process, ontology, approval, and schedule event.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              href={`/engagements/${engagement.id}/audit`}
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-2",
              )}
            >
              Open audit trail
              <ArrowRight className="size-4" aria-hidden />
            </Link>
          </CardContent>
        </Card>
      </div>

      <EngagementExportsCard
        engagementId={engagement.id}
        engagementName={engagement.name}
      />

      <div className="grid gap-6 xl:grid-cols-2">
        <EngagementConfigPanel engagement={engagement} />
        <AgentSchedulePanel
          engagementId={engagement.id}
          valueStreams={activeStreams}
        />
      </div>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-sm">
            <Shield className="size-4 text-primary" aria-hidden />
            Governance boundary
          </CardTitle>
          <CardDescription>
            Settings and operational automation stay separate from the 7-step client
            discovery wizard so workshops stay focused on one decision per screen.
          </CardDescription>
        </CardHeader>
      </Card>
    </div>
  );
}
