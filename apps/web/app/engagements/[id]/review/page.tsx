import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { ReviewWorkspace } from "@/components/review/review-workspace";
import { requireEngagement } from "@/lib/engagement/require-engagement";

interface ReviewPageProps {
  params: Promise<{ id: string }>;
}

export default async function ReviewPage({
  params,
}: ReviewPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await requireEngagement(id);

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${id}` },
        { label: "Review" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      currentStep="review"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Review and approve"
    >
      <ReviewWorkspace engagementId={engagement.id} />
    </AppShell>
  );
}
