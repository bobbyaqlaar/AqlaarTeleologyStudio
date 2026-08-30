import Link from "next/link";
import { notFound } from "next/navigation";
import { RealityWorkspace } from "@/components/reality/reality-workspace";
import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { buttonVariants } from "@/components/ui/button";
import { engagementService } from "@/lib/services/engagement-service";
import { cn } from "@/lib/utils";

interface RealityPageProps {
  params: Promise<{ id: string }>;
}

export default async function RealityPage({
  params,
}: RealityPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await engagementService.get(id);

  if (!engagement) {
    notFound();
  }

  const loadedStreams = engagement.valueStreams
    .filter((stream) => stream.baselineLoaded)
    .map((stream) => stream.type);

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Reality ↔ Objectives" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      currentStep="teleology"
      title="Reality ↔ Objectives"
      actions={
        <Link
          href={`/engagements/${engagement.id}/workshop`}
          className={cn(buttonVariants({ size: "sm" }))}
        >
          Open workshop
        </Link>
      }
    >
      <RealityWorkspace
        engagementId={engagement.id}
        loadedStreams={loadedStreams}
      />
    </AppShell>
  );
}
