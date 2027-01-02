import { AppShell } from "@/components/shell/app-shell";
import { ClientPurposeSection } from "@/components/teleology/client-purpose-section";
import { TeleologyWorkspace } from "@/components/teleology/teleology-workspace";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { resolveStreamDisplay } from "@/lib/process/current-flow-model";
import { requireEngagement } from "@/lib/engagement/require-engagement";

interface TeleologyPageProps {
  params: Promise<{ id: string }>;
}

export default async function TeleologyPage({
  params,
}: TeleologyPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await requireEngagement(id);

  const loadedStreams = engagement.valueStreams
    .filter(
      (stream) =>
        (stream.enabled ?? true) &&
        (stream.baselineLoaded || stream.origin === "custom"),
    )
    .map((stream) => stream.type);
  const loadedStream = firstLoadedStream(engagement) ?? loadedStreams[0];
  const streamDisplays = engagement.valueStreams.map((item) =>
    resolveStreamDisplay(
      item.type,
      engagement.industry,
      engagement.valueStreams,
      engagement.valueStreamConfig,
    ),
  );

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Target State" },
      ]}
      engagementId={engagement.id}
      loadedStream={loadedStream}
      currentStep="target-state"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Target State"
    >
      <div className="mx-auto max-w-[1600px] space-y-4">
        <ClientPurposeSection engagementId={engagement.id} />
        <TeleologyWorkspace
          engagementId={engagement.id}
          loadedStreams={loadedStreams}
          streamDisplays={streamDisplays}
          enterpriseFunctions={engagement.enterpriseFunctions}
          functionUnits={engagement.functionUnits}
        />
      </div>
    </AppShell>
  );
}
