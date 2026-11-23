"use client";

import { StatusBanner } from "@/components/shared/status-banner";

interface AgentTriggerBannerProps {
  message: string;
  onDismiss: () => void;
  actionHref?: string;
  actionLabel?: string;
  className?: string;
}

/** Dismissible banner when an event-driven drafting agent completes. */
export function AgentTriggerBanner({
  message,
  onDismiss,
  actionHref,
  actionLabel = "Review",
  className,
}: AgentTriggerBannerProps): React.ReactNode {
  return (
    <StatusBanner
      variant="info"
      title="AI draft ready"
      message={message}
      actionHref={actionHref}
      actionLabel={actionLabel}
      onDismiss={onDismiss}
      className={className}
    />
  );
}
