"use client";

import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import {
  workspaceLoadPane,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";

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
  const pane = workspaceLoadPane(kind);
  if (pane === "auth") {
    return <AuthRequiredState title="Sign in required" />;
  }
  if (pane === "error") {
    return <LoadFailedState onRetry={onRetry} />;
  }
  return children;
}
