import { EngagementDeniedState } from "@/components/engagements/engagement-denied-state";

/** Sent with HTTP 403 when `requireEngagement` calls `forbidden()`. */
export default function EngagementForbiddenPage(): React.ReactNode {
  return <EngagementDeniedState />;
}
