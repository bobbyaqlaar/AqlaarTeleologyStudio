import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowRight, Gauge, GitBranch, Presentation, Rocket } from "lucide-react";
import { AgentSchedulePanel } from "@/components/engagements/agent-schedule-panel";
import { EngagementConfigPanel } from "@/components/engagements/engagement-config-panel";
import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { EngagementExportsCard } from "@/components/engagements/engagement-exports-card";
import { FunctionUnitLegend } from "@/components/functions/function-unit-legend";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { engagementService } from "@/lib/services/engagement-service";
import { VALUE_STREAM_META } from "@/lib/constants/value-streams";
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

  const activeValueStreams = engagement.valueStreams.filter(
    (stream) => stream.enabled ?? true,
  );
  const archivedCount = engagement.valueStreams.length - activeValueStreams.length;
  const loadedCount = activeValueStreams.filter(
    (stream) => stream.baselineLoaded,
  ).length;

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      currentStep="streams"
      title={engagement.name}
      actions={
        <Link
          href={`/engagements/${engagement.id}/streams`}
          className={cn(buttonVariants({ size: "sm" }), "gap-2")}
        >
          Continue to streams
          <ArrowRight className="size-4" />
        </Link>
      }
    >
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Client</CardDescription>
              <CardTitle className="text-lg">{engagement.client}</CardTitle>
            </CardHeader>
            <CardContent>
              <Badge className="capitalize">{engagement.status}</Badge>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Baselines loaded</CardDescription>
              <CardTitle className="text-lg">
                {loadedCount} / {activeValueStreams.length}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              Step 1 — load generic templates for each active value stream.
              {archivedCount > 0 ? ` ${archivedCount} archived.` : ""}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Participants</CardDescription>
              <CardTitle className="text-lg">
                {engagement.participants.length}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              Consultant-led edits with stakeholder review in later steps.
            </CardContent>
          </Card>
        </div>

        {engagement.description ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Scope</CardTitle>
              <CardDescription>{engagement.description}</CardDescription>
            </CardHeader>
          </Card>
        ) : null}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <GitBranch className="size-4 text-primary" />
              Value streams
            </CardTitle>
            <CardDescription>
              Generic cross-industry baselines for configured engagement streams.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
              {activeValueStreams.map((stream) => (
                <div
                  key={stream.id}
                  className="rounded-lg border border-border bg-muted/20 p-3"
                >
                  <p className="text-xs font-medium text-muted-foreground">
                    {VALUE_STREAM_META[stream.type].shortLabel}
                  </p>
                  <p className="mt-1 text-sm font-medium">
                    {stream.label ?? VALUE_STREAM_META[stream.type].label}
                  </p>
                  <Badge
                    variant={stream.baselineLoaded ? "default" : "secondary"}
                    className="mt-2"
                  >
                    {stream.baselineLoaded ? "Loaded" : "Pending"}
                  </Badge>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <div className="grid gap-6 xl:grid-cols-2">
          <EngagementConfigPanel engagement={engagement} />
          <AgentSchedulePanel
            engagementId={engagement.id}
            valueStreams={activeValueStreams}
          />
        </div>

        {loadedCount > 0 ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Consultant toolkit</CardTitle>
              <CardDescription>
                Guide stakeholders through processes and ontology, compare
                current state against teleology, and draft AI solution options.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-3">
              <Link
                href={`/engagements/${engagement.id}/workshop`}
                className="flex flex-col gap-2 rounded-lg border border-border bg-muted/20 p-4 transition-colors hover:bg-muted/40"
              >
                <Presentation className="size-5 text-primary" />
                <p className="text-sm font-medium">Workshop mode</p>
                <p className="text-xs text-muted-foreground">
                  Same-screen walkthrough with inline edits and parking lot.
                </p>
              </Link>
              <Link
                href={`/engagements/${engagement.id}/alignment`}
                className="flex flex-col gap-2 rounded-lg border border-border bg-muted/20 p-4 transition-colors hover:bg-muted/40"
              >
                <Gauge className="size-5 text-primary" />
                <p className="text-sm font-medium">Alignment</p>
                <p className="text-xs text-muted-foreground">
                  Current vs teleology heatmap and stream-scoped solution
                  options.
                </p>
              </Link>
              <Link
                href={`/engagements/${engagement.id}/initiatives`}
                className="flex flex-col gap-2 rounded-lg border border-border bg-muted/20 p-4 transition-colors hover:bg-muted/40"
              >
                <Rocket className="size-5 text-primary" />
                <p className="text-sm font-medium">Initiatives</p>
                <p className="text-xs text-muted-foreground">
                  Cross-stream transformation candidates that link O2C, P2P,
                  C2M, and more.
                </p>
              </Link>
            </CardContent>
          </Card>
        ) : null}

        <EngagementExportsCard
          engagementId={engagement.id}
          engagementName={engagement.name}
        />

        <FunctionUnitLegend compact units={engagement.functionUnits} />
      </div>
    </AppShell>
  );
}
