import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { InitiativesWorkspace } from "@/components/initiatives/initiatives-workspace";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { resolveStreamDisplay } from "@/lib/process/current-flow-model";
import { engagementService } from "@/lib/services/engagement-service";

interface InitiativesPageProps {
  params: Promise<{ id: string }>;
}

export default async function InitiativesPage({
  params,
}: InitiativesPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await engagementService.get(id);

  if (!engagement) {
    notFound();
  }

  const loadedStreamIds = engagement.valueStreams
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
        { label: "Gap Analysis", href: `/engagements/${id}/alignment` },
        { label: "Initiatives" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement) ?? loadedStreamIds[0]}
      currentStep="initiatives"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Initiatives"
    >
      <InitiativesWorkspace
        engagementId={engagement.id}
        streamDisplays={streamDisplays}
        enterpriseFunctions={engagement.enterpriseFunctions}
        functionUnits={engagement.functionUnits}
        loadedStreamIds={loadedStreamIds}
      />
    </AppShell>
  );
}
