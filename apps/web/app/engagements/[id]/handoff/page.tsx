import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { ReviewWorkspace } from "@/components/review/review-workspace";
import { requireEngagement } from "@/lib/engagement/require-engagement";

interface HandoffPageProps {
  params: Promise<{ id: string }>;
}

export default async function HandoffPage({
  params,
}: HandoffPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await requireEngagement(id);

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Sign-Off" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      currentStep="handoff"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Sign-Off & Handoff"
    >
      <ReviewWorkspace engagementId={engagement.id} />
    </AppShell>
  );
}
