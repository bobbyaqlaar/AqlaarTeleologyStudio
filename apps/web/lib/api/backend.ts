/** Shared fetch helper for the FastAPI backend (isomorphic: server
 * components and client components both use it). Callers catch failures
 * and fall back to the in-memory mock stores so UI-only mode still works.
 * Client-side calls carry the SSO Bearer token when signed in, otherwise
 * X-OTS-User-* demo identity headers. */

import { authHeaders } from "@/lib/auth/session";

export const API_BASE =
  process.env.NEXT_PUBLIC_OTS_API_URL ?? "http://localhost:8000";

export class BackendApiError extends Error {
  readonly status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "BackendApiError";
    this.status = status;
  }
}

export async function apiFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      cache: "no-store",
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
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
    try {
      const body = (await response.json()) as { detail?: string };
      detail = body.detail ?? detail;
    } catch {
      // ignore parse errors
    }
    throw new BackendApiError(detail, response.status);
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
  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      ...authHeaders(),
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: string };
      detail = body.detail ?? detail;
    } catch {
      // ignore parse errors
    }
    throw new BackendApiError(detail, response.status);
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
