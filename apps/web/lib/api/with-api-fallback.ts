import { BackendApiError } from "@/lib/api/backend";

export type ApiFallbackOptions = {
  /** When true (default), fall back only for network / 5xx / status 0. */
  treatAsOffline?: (err: unknown) => boolean;
};

function defaultTreatAsOffline(err: unknown): boolean {
  if (!(err instanceof BackendApiError)) {
    // Non-API errors (e.g. TypeError from fetch) → offline
    return true;
  }
  if (err.status === 0) {
    return true;
  }
  if (err.status === 401 || err.status === 403) {
    return false;
  }
  return err.status >= 500;
}

/**
 * Run an API call; on unreachable/5xx invoke `fallback`. Scope/auth errors
 * (401/403) always rethrow so the UI can show them.
 */
export async function withApiFallback<T>(
  fn: () => Promise<T>,
  fallback: () => Promise<T> | T,
  options?: ApiFallbackOptions,
): Promise<T> {
  const treatAsOffline = options?.treatAsOffline ?? defaultTreatAsOffline;
  try {
    return await fn();
  } catch (err) {
    if (treatAsOffline(err)) {
      return await fallback();
    }
    throw err;
  }
}
