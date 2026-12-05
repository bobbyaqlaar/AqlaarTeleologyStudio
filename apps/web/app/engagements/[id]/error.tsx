"use client";

import Link from "next/link";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { buttonVariants } from "@/components/ui/button";
import { engagementErrorKind } from "@/lib/engagement/engagement-error-kind";
import { cn } from "@/lib/utils";

interface EngagementErrorPageProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function EngagementErrorPage({
  error,
  reset,
}: EngagementErrorPageProps): React.ReactNode {
  const kind = engagementErrorKind(error);

  if (kind === "missing") {
    return (
      <NamedStateFrame
        tone="empty"
        title="This engagement does not exist"
        description="There is no engagement at this address. Going back does not retry a failed service."
      >
        <Link href="/engagements" className={cn(buttonVariants())}>
          Back to engagements
        </Link>
      </NamedStateFrame>
    );
  }

  if (kind === "denied") {
    return (
      <NamedStateFrame
        tone="auth"
        title="You cannot see this"
        description="Your access does not include it. This is not a missing engagement and not a service outage."
      >
        <Link href="/engagements" className={cn(buttonVariants())}>
          Back to engagements
        </Link>
      </NamedStateFrame>
    );
  }

  if (kind === "auth") {
    return <AuthRequiredState title="Sign in required" />;
  }

  if (kind === "unexpected") {
    // Nothing here says the backend was involved, so do not say it was
    // (PB-117). This is the branch a TypeError in our own render lands in.
    return (
      <NamedStateFrame
        tone="error"
        title="This screen failed to render"
        description="The error is in the app, not the service. Retrying re-renders it; it does not retry a request."
      >
        <button
          type="button"
          onClick={() => reset()}
          className={cn(buttonVariants({ variant: "outline" }))}
        >
          Try again
        </button>
      </NamedStateFrame>
    );
  }

  return (
    <LoadFailedState
      title="Could not load engagement"
      onRetry={() => reset()}
    />
  );
}
