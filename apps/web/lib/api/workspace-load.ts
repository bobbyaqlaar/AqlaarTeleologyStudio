import { isAuthRequiredError } from "@/lib/api/auth-required-error";

export type WorkspaceLoadKind = "ok" | "auth" | "error";

export function workspaceLoadKind(error: unknown): Exclude<WorkspaceLoadKind, "ok"> {
  return isAuthRequiredError(error) ? "auth" : "error";
}

export async function runWorkspaceLoad(
  fn: () => Promise<void>,
  setKind: (kind: WorkspaceLoadKind) => void,
): Promise<void> {
  try {
    await fn();
    setKind("ok");
  } catch (error: unknown) {
    setKind(workspaceLoadKind(error));
  }
}

export async function tolerateNonAuth<T>(
  fn: () => Promise<T>,
  fallback: T,
): Promise<T> {
  try {
    return await fn();
  } catch (error: unknown) {
    if (isAuthRequiredError(error)) {
      throw error;
    }
    return fallback;
  }
}

export type EngagementListView = "auth" | "error" | "empty" | "ready";

export function engagementListView(input: {
  authRequired: boolean;
  loadError: boolean;
  count: number;
}): EngagementListView {
  if (input.authRequired) {
    return "auth";
  }
  if (input.loadError) {
    return "error";
  }
  if (input.count === 0) {
    return "empty";
  }
  return "ready";
}
