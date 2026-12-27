import { isAuthRequiredError } from "@/lib/api/auth-required-error";
import { BackendApiError } from "@/lib/api/backend";

export type EngagementErrorKind =
  | "missing"
  | "denied"
  | "auth"
  | "failed"
  | "unexpected";

/** The one thing about a server error that production lets the browser see. */
export const SERVICE_FAILURE_DIGEST = "OTS_SERVICE_FAILURE";

/** Marks the error itself, so the server log keeps its status and stack. */
export function asServiceFailure(error: unknown): Error {
  const failure = error instanceof Error ? error : new Error(String(error));
  return Object.assign(failure, { digest: SERVICE_FAILURE_DIGEST });
}

function isMarkedServiceFailure(error: unknown): boolean {
  return (
    error instanceof Error &&
    "digest" in error &&
    error.digest === SERVICE_FAILURE_DIGEST
  );
}

/**
 * 404, 403, 401, a failed call, and a crash in our own render are different
 * facts.
 *
 * PB-117: `"failed"` used to be everything-else, and the screen it drives says
 * "The API did not return this view." The sign-off screen then threw a
 * TypeError while every request on the page returned 200, and the app blamed
 * the service. `"unexpected"` is reserved for an error that carries no
 * evidence the backend was involved at all (`ambiguous-signals`).
 *
 * In production Next.js redacts a SERVER component's error before a client
 * error boundary gets it: a plain Error, with only its `digest` kept. So
 * `requireEngagement` sorts the failure on the server and marks an outage with
 * SERVICE_FAILURE_DIGEST (PB-152). An unmarked plain Error is our own crash.
 */
export function engagementErrorKind(error: unknown): EngagementErrorKind {
  if (error instanceof BackendApiError) {
    if (error.status === 404) {
      return "missing";
    }
    if (error.status === 403) {
      return "denied";
    }
  }
  // Before the BackendApiError tail below, and after 403: isAuthRequiredError
  // answers true for BOTH 401 and 403, and 403 is "denied" on this screen.
  if (isAuthRequiredError(error)) {
    return "auth";
  }
  // A call that reached the backend and came back wrong. "The API did not
  // return this view" is TRUE here, and only here.
  if (error instanceof BackendApiError || isMarkedServiceFailure(error)) {
    return "failed";
  }
  return "unexpected";
}

export function streamDetailAvailability(stream: {
  baselineLoaded: boolean;
} | undefined): "missing" | "unloaded" | "ready" {
  if (!stream) {
    return "missing";
  }
  if (!stream.baselineLoaded) {
    return "unloaded";
  }
  return "ready";
}
