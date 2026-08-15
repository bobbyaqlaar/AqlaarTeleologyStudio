import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { ProcessModelWorkspace } from "@/components/process-model/process-model-workspace";
import {
  parseValueStreamId,
  VALUE_STREAM_META,
} from "@/lib/constants/value-streams";
import { engagementService } from "@/lib/services/engagement-service";

interface ProcessModelPageProps {
  params: Promise<{ id: string; streamId: string }>;
}


export default async function ProcessModelPage({
  params,
}: ProcessModelPageProps): Promise<React.ReactNode> {
  const { id, streamId } = await params;
  const streamType = parseValueStreamId(streamId);
  if (!streamType) {
    notFound();
  }
  const engagement = await engagementService.get(id);
  if (!engagement) {
    notFound();
  }
  const meta = VALUE_STREAM_META[streamType];

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Value streams", href: `/engagements/${id}/streams` },
        { label: meta.shortLabel, href: `/engagements/${id}/streams/${streamType}` },
        { label: "Process model" },
      ]}
      engagementId={engagement.id}
      currentStep="process"
      title={`Process model · ${meta.label}`}
    >
      <ProcessModelWorkspace
        engagementId={engagement.id}
        streamType={streamType}
        functionUnits={engagement.functionUnits}
      />
    </AppShell>
  );
}
