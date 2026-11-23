import type { ReactNode } from "react";
import { ParticipantScope } from "@/components/shell/participant-scope";

export default async function EngagementLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ id: string }>;
}): Promise<ReactNode> {
  const { id } = await params;
  return (
    <>
      <ParticipantScope engagementId={id} />
      {children}
    </>
  );
}
