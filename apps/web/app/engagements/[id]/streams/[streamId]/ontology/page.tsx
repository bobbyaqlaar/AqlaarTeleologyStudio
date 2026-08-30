import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { OntologyWorkspace } from "@/components/ontology/ontology-workspace";
import { firstLoadedStream } from "@/lib/constants/navigation";
import {
  parseValueStreamId,
  VALUE_STREAM_META,
} from "@/lib/constants/value-streams";
import { engagementService } from "@/lib/services/engagement-service";

interface OntologyPageProps {
  params: Promise<{ id: string; streamId: string }>;
}


export default async function OntologyPage({
  params,
}: OntologyPageProps): Promise<React.ReactNode> {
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

  // Baseline-loaded state lives in the client-side mock store, so the server
  // render can't gate on it reliably; the workspace initializes the graph.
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
        {
          label: meta.shortLabel,
          href: `/engagements/${id}/streams/${streamType}/process`,
        },
        { label: "Ontology" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      currentStep="ontology"
      title={`Ontology · ${meta.label}`}
    >
      <OntologyWorkspace
        engagementId={engagement.id}
        streamType={streamType}
        loadedStreams={loadedStreams}
        industry={engagement.industry}
      />
    </AppShell>
  );
}
