"use client";

import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { Button } from "@/components/ui/button";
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
    <div className="mx-auto flex min-h-[40vh] max-w-2xl items-center justify-center px-6">
      <div className="w-full space-y-3 rounded-xl border border-border bg-card p-6 text-center">
        <p className="font-medium">Could not load engagement</p>
        <p className="text-sm text-muted-foreground">
          {error.message || "Something went wrong while loading this engagement."}
        </p>
        <div className="flex justify-center">
          <Button variant="outline" onClick={() => reset()}>
            Try again
          </Button>
        </div>
      </div>
    </div>
  );
}
