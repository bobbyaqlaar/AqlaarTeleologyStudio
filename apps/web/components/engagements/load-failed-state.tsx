"use client";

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
    <div className="mx-auto flex min-h-[40vh] max-w-2xl items-center justify-center px-6">
      <div className="w-full space-y-3 rounded-xl border border-border bg-card p-6 text-center">
        <p className="font-medium">{title}</p>
        <p className="text-sm text-muted-foreground">
          The API did not return this view. Try again when the service is up.
        </p>
        <div className="flex justify-center">
          <Button variant="outline" onClick={() => onRetry()}>
            Try again
          </Button>
        </div>
      </div>
    </div>
  );
}
