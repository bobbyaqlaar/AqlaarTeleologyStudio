"use client";

import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface NoBaselinesEmptyStateProps {
  engagementId: string;
  className?: string;
  title?: string;
  description?: string;
}

/** Shared empty gate when no stream baselines are loaded yet. */
export function NoBaselinesEmptyState({
  engagementId,
  className,
  title = "No baselines loaded yet",
  description = "Load at least one value-stream baseline to continue.",
}: NoBaselinesEmptyStateProps): React.ReactNode {
  return (
    <div
      className={cn(
        "mx-auto max-w-2xl space-y-3 rounded-xl border border-border bg-card p-6 text-center",
        className,
      )}
    >
      <p className="font-medium">{title}</p>
      <p className="text-sm text-muted-foreground">{description}</p>
      <Link
        href={`/engagements/${engagementId}/streams`}
        className={cn(buttonVariants({ size: "sm" }))}
      >
        Go to value streams
      </Link>
    </div>
  );
}
