 "use client";

import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import type { WorkspaceLoadKind } from "@/lib/api/workspace-load";

export function WorkspaceLoadingState({
  message,
}: {
  message: string;
}): React.ReactNode {
  return <NamedStateFrame tone="loading" title={message} />;
}

interface WorkspaceLoadSwitchProps {
  loading: boolean;
  kind: WorkspaceLoadKind;
  onRetry: () => void;
  loadingMessage?: string;
  loadingFallback?: React.ReactNode;
  children?: React.ReactNode;
}

export function WorkspaceLoadSwitch({
  loading,
  kind,
  onRetry,
  loadingMessage = "Loading…",
  loadingFallback,
  children = null,
}: WorkspaceLoadSwitchProps): React.ReactNode {
  if (loading) {
    return loadingFallback ?? <WorkspaceLoadingState message={loadingMessage} />;
  }
  if (kind === "auth") {
    return <AuthRequiredState title="Sign in required" />;
  }
  if (kind === "error") {
    return <LoadFailedState onRetry={onRetry} />;
  }
  return children;
}
