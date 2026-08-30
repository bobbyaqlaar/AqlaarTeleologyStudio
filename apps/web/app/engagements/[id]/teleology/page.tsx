import Link from "next/link";
import { notFound } from "next/navigation";
import { AppShell } from "@/components/shell/app-shell";
import { TeleologyWorkspace } from "@/components/teleology/teleology-workspace";
import { buttonVariants } from "@/components/ui/button";
import { firstLoadedStream, workflowStepHref } from "@/lib/constants/navigation";
import { engagementService } from "@/lib/services/engagement-service";
import { cn } from "@/lib/utils";

interface TeleologyPageProps {
  params: Promise<{ id: string }>;
}

export default async function TeleologyPage({
  params,
}: TeleologyPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await engagementService.get(id);

  if (!engagement) {
    notFound();
  }

  const loadedStreams = engagement.valueStreams
    .filter((stream) => stream.baselineLoaded)
    .map((stream) => stream.type);
  const loadedStream = firstLoadedStream(engagement);

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Teleology" },
      ]}
      engagementId={engagement.id}
      loadedStream={loadedStream}
      currentStep="teleology"
      title="Teleology matrix"
      actions={
        loadedStream ? (
          <Link
            href={workflowStepHref(engagement.id, "ontology", loadedStream)}
            className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
          >
            View ontology
          </Link>
        ) : (
          <Link
            href={`/engagements/${engagement.id}/streams`}
            className={cn(buttonVariants({ size: "sm" }))}
          >
            Load streams
          </Link>
        )
      }
    >
      <TeleologyWorkspace
        engagementId={engagement.id}
        loadedStreams={loadedStreams}
      />
    </AppShell>
  );
}
