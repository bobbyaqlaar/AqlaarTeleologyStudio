"use client";

import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import type { WorkspaceLoadKind } from "@/lib/api/workspace-load";

interface WorkspaceLoadSwitchProps {
  loading: boolean;
  kind: WorkspaceLoadKind;
  onRetry: () => void;
  loadingFallback: React.ReactNode;
  children: React.ReactNode;
}

export function WorkspaceLoadSwitch({
  loading,
  kind,
  onRetry,
  loadingFallback,
  children,
}: WorkspaceLoadSwitchProps): React.ReactNode {
  if (loading) {
    return loadingFallback;
  }
  if (kind === "auth") {
    return <AuthRequiredState />;
  }
  if (kind === "error") {
    return <LoadFailedState onRetry={onRetry} />;
  }
  return children;
}
