import { redirect } from "next/navigation";

interface ReviewPageProps {
  params: Promise<{ id: string }>;
}

/** Step 7 moved to /handoff (PB-105). Links people saved still work. */
export default async function ReviewPage({
  params,
}: ReviewPageProps): Promise<never> {
  const { id } = await params;
  redirect(`/engagements/${id}/handoff`);
}
