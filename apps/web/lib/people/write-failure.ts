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
 * Why a change to one of an engagement's lists did not go through.
 *
 * `missing` is a 404: the item, or whoever is asking, is no longer there. The
 * caller finds out which by reading the engagement again.
 * `unavailable` covers a lost reply, so it does not claim nothing was saved.
 */
export function writeFailure(
  error: unknown,
  missing = "this person is no longer on the engagement",
): WriteFailure {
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
      message: `Not saved: ${missing}.`,
    };
  }
  if (status >= 400 && status < 500 && error instanceof Error) {
    const reason = error.message.replace(/\.$/, "");
    return { kind: "refused", message: `Not saved: ${reason}.` };
  }
  return {
    kind: "unavailable",
    message:
      "The service did not answer, so this may not have been saved. " +
      "Check the list, then try again.",
  };
}
