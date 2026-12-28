import { PeopleWorkspace } from "@/components/people/people-workspace";
import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { requireEngagement } from "@/lib/engagement/require-engagement";

interface PeoplePageProps {
  params: Promise<{ id: string }>;
}

export default async function EngagementPeoplePage({
  params,
}: PeoplePageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await requireEngagement(id);

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${engagement.id}` },
        {
          label: "Settings & Governance",
          href: `/engagements/${engagement.id}/settings`,
        },
        { label: "People" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="People"
    >
      <PeopleWorkspace initial={engagement} />
    </AppShell>
  );
}
