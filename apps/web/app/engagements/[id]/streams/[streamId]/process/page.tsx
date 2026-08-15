import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { ProcessWorkspace } from "@/components/process/process-workspace";
import {
  parseValueStreamId,
  VALUE_STREAM_META,
} from "@/lib/constants/value-streams";
import { engagementService } from "@/lib/services/engagement-service";

interface ProcessPageProps {
  params: Promise<{ id: string; streamId: string }>;
}


export default async function ProcessPage({
  params,
}: ProcessPageProps): Promise<React.ReactNode> {
  const { id, streamId } = await params;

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
      currentStep="process"
      title={`Process map · ${meta.label}`}
    >
      <ProcessWorkspace
        engagementId={engagement.id}
        streamType={streamType}
        loadedStreams={loadedStreams}
        industry={engagement.industry}
        functionUnits={engagement.functionUnits}
      />
    </AppShell>
  );
}
