import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { ProcessUnifiedWorkspace } from "@/components/process/process-unified-workspace";
import { firstLoadedStream } from "@/lib/constants/navigation";
import {
  parseValueStreamId,
  VALUE_STREAM_META,
} from "@/lib/constants/value-streams";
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

  const streamType = parseValueStreamId(streamId);
  if (!streamType) {
    notFound();
  }
  const engagement = await engagementService.get(id);

  if (!engagement) {
    notFound();
  }

  const stream = engagement.valueStreams.find((item) => item.type === streamType);

  if (!stream) {
    notFound();
  }

  const loadedStreams = engagement.valueStreams
    .filter((item) => item.baselineLoaded || item.type === streamType)
    .map((item) => item.type);

  const meta = VALUE_STREAM_META[streamType];
  const initialView = view === "bpmn" ? "bpmn" : "steps";

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Value streams", href: `/engagements/${id}/streams` },
        { label: meta.shortLabel, href: `/engagements/${id}/streams/${streamType}` },
        { label: "Process" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      currentStep="process"
      title={`Process · ${meta.label}`}
    >
      <ProcessUnifiedWorkspace
        engagementId={engagement.id}
        streamType={streamType}
        loadedStreams={loadedStreams}
        industry={engagement.industry}
        functionUnits={engagement.functionUnits}
        initialView={initialView}
      />
    </AppShell>
  );
}
