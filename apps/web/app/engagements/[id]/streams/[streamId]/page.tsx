import Link from "next/link";
import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  parseValueStreamId,
  VALUE_STREAM_META,
} from "@/lib/constants/value-streams";
import { streamDetailAvailability } from "@/lib/engagement/engagement-error-kind";
import { requireEngagement } from "@/lib/engagement/require-engagement";
import { cn } from "@/lib/utils";

interface StreamDetailPageProps {
  params: Promise<{ id: string; streamId: string }>;
}

export default async function StreamDetailPage({
  params,
}: StreamDetailPageProps): Promise<React.ReactNode> {
  const { id, streamId } = await params;

  const streamType = parseValueStreamId(streamId);
  if (!streamType) {
    notFound();
  }

  const engagement = await requireEngagement(id);

  const stream = engagement.valueStreams.find((item) => item.type === streamType);
  const availability = streamDetailAvailability(stream);

  if (availability === "missing") {
    notFound();
  }

  const meta = VALUE_STREAM_META[streamType];

  return (
    <AppShell
      loadedStream={firstLoadedStream(engagement)}
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${engagement.id}` },
        {
          label: "Value streams",
          href: `/engagements/${engagement.id}/streams`,
        },
        { label: meta.shortLabel },
      ]}
      engagementId={engagement.id}
      currentStep="streams"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title={`${meta.shortLabel} · ${meta.label}`}
      actions={
        <Link
          href={`/engagements/${engagement.id}/streams/${streamType}/process`}
          className={cn(buttonVariants({ size: "sm" }))}
        >
          Open process editor
        </Link>
      }
    >
      <Card className="mx-auto max-w-3xl">
        <CardHeader>
          <CardTitle>
            {availability === "unloaded" ? "Baseline not loaded" : "Baseline loaded"}
          </CardTitle>
          <CardDescription>
            {availability === "unloaded"
              ? "This process is on the engagement. Load its baseline from the streams page. It is not missing."
              : "Generic template ready. Customize the BPMN process map in the process editor."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Badge>{meta.label}</Badge>
          <p className="text-sm text-muted-foreground">
            Step 2 — map tasks, assign function units, and collect stakeholder
            comments during workshops.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link
              href={`/engagements/${engagement.id}/streams/${streamType}/process`}
              className={buttonVariants()}
            >
              Edit process (BPMN)
            </Link>
            <Link
              href={`/engagements/${engagement.id}/streams/${streamType}/ontology`}
              className={cn(buttonVariants({ variant: "secondary" }))}
            >
              Edit ontology (OWL)
            </Link>
            <Link
              href={`/engagements/${engagement.id}/streams`}
              className={cn(buttonVariants({ variant: "outline" }))}
            >
              Back to all streams
            </Link>
          </div>
        </CardContent>
      </Card>
    </AppShell>
  );
}
