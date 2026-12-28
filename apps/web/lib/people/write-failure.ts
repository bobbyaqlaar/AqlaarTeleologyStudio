import { BackendApiError } from "@/lib/api/backend";

export type WriteFailureKind =
  | "refused"
  | "missing"
  | "signed-out"
  | "unavailable";

export interface WriteFailure {
  kind: WriteFailureKind;
  message: string;
}

/**
 * Why a change to an engagement's people did not go through.
 *
 * `missing` is a 404: the person, or whoever is asking, is no longer on the
 * engagement. The caller finds out which by reading the engagement again.
 * `unavailable` covers a lost reply, so it does not claim nothing was saved.
 */
export function writeFailure(error: unknown): WriteFailure {
  const status = error instanceof BackendApiError ? error.status : 0;
  if (status === 401) {
    return {
      kind: "signed-out",
      message: "Not saved: your sign-in has ended. Sign in again to continue.",
    };
  }
  if (status === 404) {
    return {
      kind: "missing",
      message: "Not saved: this person is no longer on the engagement.",
    };
  }
  if (status >= 400 && status < 500 && error instanceof Error) {
    return { kind: "refused", message: `Not saved: ${error.message}.` };
  }
  return {
    kind: "unavailable",
    message:
      "The service did not answer, so this may not have been saved. " +
      "Check the list, then try again.",
  };
}
