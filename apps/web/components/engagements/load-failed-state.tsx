"use client";

import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { Button } from "@/components/ui/button";

interface LoadFailedStateProps {
  title?: string;
  onRetry: () => void;
}

export function LoadFailedState({
  title = "Couldn't load this workspace",
  onRetry,
}: LoadFailedStateProps): React.ReactNode {
  return (
    <NamedStateFrame
      tone="error"
      title={title}
      description="The API did not return this view. Try again when the service is up."
    >
      <Button variant="outline" onClick={() => onRetry()}>
        Try again
      </Button>
    </NamedStateFrame>
  );
}
