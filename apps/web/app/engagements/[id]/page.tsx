import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowRight, Building2, Compass, Layers } from "lucide-react";
import { AppShell } from "@/components/shell/app-shell";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { industryLabel } from "@/lib/constants/industries";
import { WORKFLOW_STEPS, firstLoadedStream } from "@/lib/constants/navigation";
import { VALUE_STREAM_META, parseValueStreamId } from "@/lib/constants/value-streams";
import { engagementService } from "@/lib/services/engagement-service";
import { cn } from "@/lib/utils";

interface EngagementDashboardPageProps {
  params: Promise<{ id: string }>;
}

export default async function EngagementDashboardPage({
  params,
}: EngagementDashboardPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await engagementService.get(id);

  if (!engagement) {
    notFound();
  }

  const activeProcesses = engagement.valueStreams.filter(
    (stream) => stream.enabled ?? true,
  );
  const functions = resolveEnterpriseFunctions(
    engagement.enterpriseFunctions,
    engagement.functionUnits,
  );

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title={engagement.name}
    >
      <div className="mx-auto max-w-5xl space-y-6">
        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Client & vertical</CardDescription>
              <CardTitle className="text-lg">{engagement.client}</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center gap-2">
              <Badge variant="secondary">{industryLabel(engagement.industry)}</Badge>
              <Badge className="capitalize">{engagement.status}</Badge>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Processes in scope</CardDescription>
              <CardTitle className="flex items-center gap-2 text-lg">
                <Layers className="size-4 text-primary" aria-hidden />
                {activeProcesses.length}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              {activeProcesses
                .slice(0, 3)
                .map((stream) => {
                  const known = parseValueStreamId(stream.type);
                  return (
                    stream.label ??
                    (known ? VALUE_STREAM_META[known].shortLabel : stream.type)
                  );
                })
                .join(", ")}
              {activeProcesses.length > 3
                ? ` +${activeProcesses.length - 3} more`
                : ""}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Enterprise functions</CardDescription>
              <CardTitle className="flex items-center gap-2 text-lg">
                <Building2 className="size-4 text-primary" aria-hidden />
                {functions.length}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              Mapped to client terminology in Step 1.
            </CardContent>
          </Card>
        </div>

        {engagement.description ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Engagement brief</CardTitle>
              <CardDescription>{engagement.description}</CardDescription>
            </CardHeader>
          </Card>
        ) : null}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Compass className="size-4 text-primary" aria-hidden />
              Consultant Discovery Wizard
            </CardTitle>
            <CardDescription>
              Follow the 7-step linear journey — one decision per screen, from scope
              and current flows to deterministic-first initiatives and AgentSmith
              Phase 2 handoff.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {WORKFLOW_STEPS.map((step) => (
                <li
                  key={step.step}
                  className="rounded-lg border border-border bg-muted/20 px-3 py-2 text-xs"
                >
                  <span className="font-mono text-muted-foreground">
                    Step {step.number}
                  </span>
                  <p className="mt-0.5 font-medium text-foreground">
                    {step.label}
                  </p>
                </li>
              ))}
            </ol>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
              <p className="text-xs text-muted-foreground">
                Connectors, schedules, exports, and audit trail live in Settings &
                Governance (gear icon in header).
              </p>
              <Link
                href={`/engagements/${engagement.id}/streams`}
                className={cn(buttonVariants({ size: "sm" }), "gap-2")}
              >
                Start Step 1: Scope & Directory
                <ArrowRight className="size-4" aria-hidden />
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
