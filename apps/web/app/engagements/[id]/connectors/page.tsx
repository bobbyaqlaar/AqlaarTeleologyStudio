import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { ConnectorsWorkspace } from "@/components/connectors/connectors-workspace";
import { streamIsEnabled } from "@/lib/scope/stream-scope";
import { requireEngagement } from "@/lib/engagement/require-engagement";

interface ConnectorsPageProps {
  params: Promise<{ id: string }>;
}

export default async function ConnectorsPage({
  params,
}: ConnectorsPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await requireEngagement(id);

  const loadedStreams = engagement.valueStreams
    .filter((stream) => streamIsEnabled(stream) && stream.baselineLoaded)
    .map((stream) => stream.type);

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Settings", href: `/engagements/${id}/settings` },
        { label: "Connectors" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Enterprise connectors"
    >
      <ConnectorsWorkspace
        engagementId={engagement.id}
        loadedStreams={loadedStreams}
      />
    </AppShell>
  );
}
