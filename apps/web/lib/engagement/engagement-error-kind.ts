import { isAuthRequiredError } from "@/lib/api/auth-required-error";
import { BackendApiError } from "@/lib/api/backend";

export type EngagementErrorKind =
  | "missing"
  | "denied"
  | "auth"
  | "failed"
  | "unexpected";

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
 * KNOWN LIMIT: Next.js redacts a SERVER component's error before it reaches a
 * client error boundary, so a server-side API failure arrives as a plain Error
 * and reads "unexpected" here. That is not worse than before — it previously
 * read "failed" and asserted an outage on the same absent evidence — but it is
 * not a full answer either. A client component's error, which is what PB-117
 * was, is not redacted.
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
  if (error instanceof BackendApiError) {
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
