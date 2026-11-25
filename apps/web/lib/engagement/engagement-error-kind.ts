import { isAuthRequiredError } from "@/lib/api/auth-required-error";
import { BackendApiError } from "@/lib/api/backend";

export type EngagementErrorKind = "missing" | "denied" | "auth" | "failed";

/** 404, 403, 401, and every other failure are different facts. */
export function engagementErrorKind(error: unknown): EngagementErrorKind {
  if (error instanceof BackendApiError) {
    if (error.status === 404) {
      return "missing";
    }
    if (error.status === 403) {
      return "denied";
    }
  }
  if (isAuthRequiredError(error)) {
    return "auth";
  }
  return "failed";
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
