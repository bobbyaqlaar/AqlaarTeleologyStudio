"use client";

import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { isAuthRequiredError } from "@/lib/api/auth-required-error";

interface EngagementErrorPageProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function EngagementErrorPage({
  error,
  reset,
}: EngagementErrorPageProps): React.ReactNode {
  if (isAuthRequiredError(error)) {
    return <AuthRequiredState title="Sign in required" />;
  }

  return (
    <LoadFailedState
      title="Could not load engagement"
      onRetry={() => reset()}
    />
  );
}
