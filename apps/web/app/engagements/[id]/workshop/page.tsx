import { WorkshopWorkspace } from "@/components/workshop/workshop-workspace";
import { requireEngagement } from "@/lib/engagement/require-engagement";

interface WorkshopPageProps {
  params: Promise<{ id: string }>;
}

/** Full-screen presenter surface — no app shell; the consultant shares this
 * screen with stakeholders during the session. */
export default async function WorkshopPage({
  params,
}: WorkshopPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await requireEngagement(id);

  return <WorkshopWorkspace engagement={engagement} />;
}
