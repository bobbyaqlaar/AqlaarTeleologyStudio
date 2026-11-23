import { notFound } from "next/navigation";
import { AlignmentWorkspace } from "@/components/alignment/alignment-workspace";
import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { resolveStreamDisplay } from "@/lib/process/current-flow-model";
import { engagementService } from "@/lib/services/engagement-service";

interface AlignmentPageProps {
  params: Promise<{ id: string }>;
}

export default async function AlignmentPage({
  params,
}: AlignmentPageProps): Promise<React.ReactNode> {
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
        { label: "Scope & Directory", href: `/engagements/${id}/streams` },
        { label: "Target State", href: `/engagements/${id}/teleology` },
        { label: "Gap Analysis" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement) ?? loadedStreams[0]}
      currentStep="gap-analysis"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Gap Analysis"
    >
      <AlignmentWorkspace
        engagementId={engagement.id}
        streamDisplays={streamDisplays}
        enterpriseFunctions={engagement.enterpriseFunctions}
        functionUnits={engagement.functionUnits}
      />
    </AppShell>
  );
}
