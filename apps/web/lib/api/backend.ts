/** Shared fetch helper for the FastAPI backend (isomorphic: server
 * components and client components both use it). Failed HTTP throws
 * `BackendApiError` so named load states and write banners can fire.
 * Client-side calls carry the SSO Bearer token when signed in, otherwise
 * X-OTS-User-* demo identity headers. */

import { REFRESHED_ACCESS_HEADER } from "@/lib/auth/auth-headers";
import { refreshSession } from "@/lib/auth/refresh-session";
import { authHeaders } from "@/lib/auth/session";
import { endpointOr } from "@/lib/config/endpoints";
import type { ShaclViolation } from "@/lib/types";

export const API_BASE = endpointOr(
  process.env.NEXT_PUBLIC_OTS_API_URL,
  "profiles.dev.api",
);

interface ApiErrorBody {
  detail?:
    | string
    | { message?: string; violations?: ShaclViolation[]; saved?: boolean };
}

export class BackendApiError extends Error {
  readonly status: number;
  readonly violations?: ShaclViolation[];
  /** The change is stored; what failed came after it (PB-175). */
  readonly saved: boolean;

  constructor(
    message: string,
    status = 0,
    violations?: ShaclViolation[],
    saved = false,
  ) {
    super(message);
    this.name = "BackendApiError";
    this.status = status;
    this.violations = violations;
    this.saved = saved;
  }
}

function parseApiErrorBody(body: ApiErrorBody, fallback: string): {
  detail: string;
  violations?: ShaclViolation[];
  saved?: boolean;
} {
  if (typeof body.detail === "string") {
    return { detail: body.detail };
  }

  if (typeof body.detail === "object" && body.detail) {
    return {
      detail: body.detail.message ?? fallback,
      violations: body.detail.violations,
      saved: body.detail.saved,
    };
  }

  return { detail: fallback };
}

async function resolveAuthHeaders(): Promise<Record<string, string>> {
  if (typeof window !== "undefined") {
    return authHeaders();
  }
  const { serverAuthHeaders } = await import("@/lib/auth/server-auth-headers");
  return serverAuthHeaders();
}

function mergeRequestHeaders(
  jsonContentType: boolean,
  auth: Record<string, string>,
  extra?: HeadersInit,
): Headers {
  const headers = new Headers();
  if (jsonContentType) {
    headers.set("Content-Type", "application/json");
  }
  for (const [key, value] of Object.entries(auth)) {
    headers.set(key, value);
  }
  if (extra !== undefined) {
    new Headers(extra).forEach((value, key) => {
      headers.set(key, value);
    });
  }
  headers.delete(REFRESHED_ACCESS_HEADER);
  return headers;
}

async function send(
  path: string,
  init: RequestInit | undefined,
  jsonContentType: boolean,
): Promise<Response> {
  const resolvedAuthHeaders = await resolveAuthHeaders();
  return fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: mergeRequestHeaders(
      jsonContentType,
      resolvedAuthHeaders,
      init?.headers,
    ),
  });
}

async function throwForFailedResponse(response: Response): Promise<void> {
  if (response.ok) {
    return;
  }
  let detail = response.statusText;
  let violations: ShaclViolation[] | undefined;
  let saved: boolean | undefined;
  try {
    const body = (await response.json()) as ApiErrorBody;
    ({ detail, violations, saved } = parseApiErrorBody(body, detail));
  } catch {
    // ignore parse errors
  }
  throw new BackendApiError(detail, response.status, violations, saved);
}

async function withClientRefreshRetry<T>(sendOnce: () => Promise<T>): Promise<T> {
  try {
    return await sendOnce();
  } catch (error: unknown) {
    if (
      typeof window === "undefined" ||
      !(error instanceof BackendApiError) ||
      error.status !== 401
    ) {
      throw error;
    }
    const session = await refreshSession();
    if (session === null) {
      throw error;
    }
    return sendOnce();
  }
}

export async function apiFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  return withClientRefreshRetry(async () => {
    let response: Response;
    try {
      response = await send(path, init, true);
    } catch (err) {
      throw new BackendApiError(
        err instanceof Error ? err.message : "Network error",
        0,
      );
    }

    await throwForFailedResponse(response);

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  });
}

/** Binary download (PDF, CSV, etc.) — does not force JSON Content-Type. */
export async function apiDownload(
  path: string,
  init?: RequestInit,
): Promise<Blob> {
  return withClientRefreshRetry(async () => {
    const response = await send(path, init, false);
    await throwForFailedResponse(response);
    return response.blob();
  });
}

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export { triggerBrowserDownload };
