import { AuthRequiredState } from "@/components/engagements/auth-required-state";

/** Sent with HTTP 401 when `requireEngagement` calls `unauthorized()`. */
export default function EngagementUnauthorizedPage(): React.ReactNode {
  return <AuthRequiredState title="Sign in required" />;
}
