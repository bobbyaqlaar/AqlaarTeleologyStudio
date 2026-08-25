import { isAuthRequiredError } from "@/lib/api/auth-required-error";
import { withApiFallback } from "@/lib/api/with-api-fallback";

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
  return withApiFallback(fn, () => fallback, {
    treatAsOffline: (error) => !isAuthRequiredError(error),
  });
}

export function workspaceLoadPane(
  kind: WorkspaceLoadKind,
): "auth" | "error" | "ready" {
  if (kind === "auth") {
    return "auth";
  }
  if (kind === "error") {
    return "error";
  }
  return "ready";
}

export async function readLoadResult<T>(
  fn: () => Promise<T[]>,
): Promise<{ authRequired: boolean; loadError: boolean; items: T[] }> {
  try {
    const items = await fn();
    return { authRequired: false, loadError: false, items };
  } catch (error: unknown) {
    const kind = workspaceLoadKind(error);
    return {
      authRequired: kind === "auth",
      loadError: kind === "error",
      items: [],
    };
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
