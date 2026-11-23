import { notFound } from "next/navigation";
import { RealityWorkspace } from "@/components/reality/reality-workspace";
import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { resolveStreamDisplay } from "@/lib/process/current-flow-model";
import { engagementService } from "@/lib/services/engagement-service";

interface RealityPageProps {
  params: Promise<{ id: string }>;
}

/** Side compare tool (not a wizard step). Linked from Target State / Gap Analysis. */
export default async function RealityPage({
  params,
}: RealityPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await engagementService.get(id);

  if (!engagement) {
    notFound();
  }

  const loadedStreams = engagement.valueStreams
    .filter(
      (stream) =>
        (stream.enabled ?? true) &&
        (stream.baselineLoaded || stream.origin === "custom"),
    )
    .map((stream) => stream.type);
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
        { label: "Gap Analysis", href: `/engagements/${id}/alignment` },
        { label: "Reality compare" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement) ?? loadedStreams[0]}
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Reality ↔ Target"
    >
      <RealityWorkspace
        engagementId={engagement.id}
        loadedStreams={loadedStreams}
        streamDisplays={streamDisplays}
      />
    </AppShell>
  );
}
