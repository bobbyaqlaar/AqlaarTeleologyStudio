import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { ProcessUnifiedWorkspace } from "@/components/process/process-unified-workspace";
import { firstLoadedStream } from "@/lib/constants/navigation";
import {
  parseProcessStreamId,
  resolveStreamDisplay,
} from "@/lib/process/current-flow-model";
import { engagementService } from "@/lib/services/engagement-service";

interface ProcessPageProps {
  params: Promise<{ id: string; streamId: string }>;
  searchParams: Promise<{ view?: string }>;
}

export default async function ProcessPage({
  params,
  searchParams,
}: ProcessPageProps): Promise<React.ReactNode> {
  const { id, streamId } = await params;
  const { view } = await searchParams;

  const streamType = parseProcessStreamId(streamId);
  if (!streamType) {
    notFound();
  }

  const engagement = await engagementService.get(id);
  if (!engagement) {
    notFound();
  }

  const stream = engagement.valueStreams.find(
    (item) => item.type === streamType,
  );
  if (!stream) {
    notFound();
  }

  const loadedStreams = engagement.valueStreams
    .filter(
      (item) =>
        (item.enabled ?? true) &&
        (item.baselineLoaded || item.type === streamType),
    )
    .map((item) => item.type);

  const display = resolveStreamDisplay(
    streamType,
    engagement.industry,
    engagement.valueStreams,
    engagement.valueStreamConfig,
  );
  const streamDisplays = engagement.valueStreams.map((item) =>
    resolveStreamDisplay(
      item.type,
      engagement.industry,
      engagement.valueStreams,
      engagement.valueStreamConfig,
    ),
  );
  const initialView = view === "bpmn" ? "bpmn" : "steps";

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Scope & Directory", href: `/engagements/${id}/streams` },
        {
          label: display.shortLabel,
          href: `/engagements/${id}/streams/${streamType}/process`,
        },
        { label: "Current Flow" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement) ?? streamType}
      currentStep="current-flow"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title={`Current Flow · ${display.label}`}
    >
      <ProcessUnifiedWorkspace
        engagementId={engagement.id}
        streamType={streamType}
        loadedStreams={loadedStreams}
        streamDisplays={streamDisplays}
        industry={engagement.industry}
        functionUnits={engagement.functionUnits}
        enterpriseFunctions={engagement.enterpriseFunctions}
        streamOrigin={stream.origin ?? display.origin}
        initialView={initialView}
      />
    </AppShell>
  );
}
