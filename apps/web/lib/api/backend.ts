/** Shared fetch helper for the FastAPI backend (isomorphic: server
 * components and client components both use it). Callers catch failures
 * and fall back to the in-memory mock stores so UI-only mode still works.
 * Client-side calls carry the SSO Bearer token when signed in, otherwise
 * X-OTS-User-* demo identity headers. */

import { authHeaders } from "@/lib/auth/session";
import type { ShaclViolation } from "@/lib/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_OTS_API_URL ?? "http://localhost:8000";

interface ApiErrorBody {
  detail?: string | { message?: string; violations?: ShaclViolation[] };
}

export class BackendApiError extends Error {
  readonly status: number;
  readonly violations?: ShaclViolation[];

  constructor(message: string, status = 0, violations?: ShaclViolation[]) {
    super(message);
    this.name = "BackendApiError";
    this.status = status;
    this.violations = violations;
  }
}

function parseApiErrorBody(body: ApiErrorBody, fallback: string): {
  detail: string;
  violations?: ShaclViolation[];
} {
  if (typeof body.detail === "string") {
    return { detail: body.detail };
  }

  if (typeof body.detail === "object" && body.detail) {
    return {
      detail: body.detail.message ?? fallback,
      violations: body.detail.violations,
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

export async function apiFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const resolvedAuthHeaders = await resolveAuthHeaders();
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      cache: "no-store",
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...resolvedAuthHeaders,
        ...init?.headers,
      },
    });
  } catch (err) {
    throw new BackendApiError(
      err instanceof Error ? err.message : "Network error",
      0,
    );
  }

  if (!response.ok) {
    let detail = response.statusText;
    let violations: ShaclViolation[] | undefined;
    try {
      const body = (await response.json()) as ApiErrorBody;
      ({ detail, violations } = parseApiErrorBody(body, detail));
    } catch {
      // ignore parse errors
    }
    throw new BackendApiError(detail, response.status, violations);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

/** Binary download (PDF, CSV, etc.) — does not force JSON Content-Type. */
export async function apiDownload(
  path: string,
  init?: RequestInit,
): Promise<Blob> {
  const resolvedAuthHeaders = await resolveAuthHeaders();
  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      ...resolvedAuthHeaders,
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let detail = response.statusText;
    let violations: ShaclViolation[] | undefined;
    try {
      const body = (await response.json()) as ApiErrorBody;
      ({ detail, violations } = parseApiErrorBody(body, detail));
    } catch {
      // ignore parse errors
    }
    throw new BackendApiError(detail, response.status, violations);
  }

  return response.blob();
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
