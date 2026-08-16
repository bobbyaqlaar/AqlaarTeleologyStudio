import { redirect } from "next/navigation";

interface ProcessModelPageProps {
  params: Promise<{ id: string; streamId: string }>;
}

/** Legacy Actor–Method URL → unified Process workspace (Steps default). */
export default async function ProcessModelPage({
  params,
}: ProcessModelPageProps): Promise<never> {
  const { id, streamId } = await params;
  redirect(`/engagements/${id}/streams/${streamId}/process`);
}
