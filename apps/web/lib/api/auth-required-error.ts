import { BackendApiError } from "@/lib/api/backend";

type ErrorWithStatus = Error & {
  status?: number;
};

const AUTH_REQUIRED_MESSAGE = /401|403|Bearer token required|Unauthorized/i;

export function isAuthRequiredError(error: unknown): boolean {
  if (error instanceof BackendApiError) {
    return error.status === 401 || error.status === 403;
  }

  if (!(error instanceof Error)) {
    return false;
  }

  const errorWithStatus = error as ErrorWithStatus;
  if (errorWithStatus.status === 401 || errorWithStatus.status === 403) {
    return true;
  }

  return AUTH_REQUIRED_MESSAGE.test(error.message);
}
