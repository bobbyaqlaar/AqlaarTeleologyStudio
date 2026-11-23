import type { FunctionalUnit, UserRole } from "@/lib/types";

/** In-memory auth state shared by the fetch helpers (client-side only).
 * SSO session wins; otherwise the dev role switcher identity is sent via
 * X-OTS-User-* headers so audit events attribute correctly. */

export interface AuthSession {
  accessToken: string;
  idToken?: string;
  expiresAt: number; // epoch ms
  sub: string;
  name: string;
  role: UserRole;
}

const STORAGE_KEY = "ots.oidc.session";

export function defaultIdentityForRole(role: UserRole): {
  id: string;
  name: string;
  role: UserRole;
} {
  if (role === "stakeholder") {
    return { id: "user-stakeholder", name: "Stakeholder", role };
  }
  if (role === "administrator") {
    return { id: "user-administrator", name: "Administrator", role };
  }
  return { id: "user-consultant", name: "Consultant", role };
}

export function actorIdentityFromSession(
  session: AuthSession | null,
  role: UserRole,
): { id: string; name: string; role: UserRole } {
  if (session) {
    return { id: session.sub, name: session.name, role: session.role };
  }
  return defaultIdentityForRole(role);
}

let currentSession: AuthSession | null = null;
let sessionGeneration = 0;
let demoIdentity: { id: string; name: string; role: UserRole } =
  defaultIdentityForRole("consultant");
let demoFunctionUnits: FunctionalUnit[] = ["finance", "operations"];

export function getSessionGeneration(): number {
  return sessionGeneration;
}

export function setAuthSession(session: AuthSession | null): void {
  currentSession = session;
  if (session === null) {
    sessionGeneration += 1;
  }
  if (typeof window === "undefined") {
    return;
  }
  if (session) {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  } else {
    window.sessionStorage.removeItem(STORAGE_KEY);
  }
}

export function getAuthSession(): AuthSession | null {
  if (currentSession && currentSession.expiresAt > Date.now()) {
    return currentSession;
  }
  if (typeof window === "undefined") {
    return null;
  }
  const raw = window.sessionStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as AuthSession;
    if (parsed.expiresAt <= Date.now()) {
      window.sessionStorage.removeItem(STORAGE_KEY);
      return null;
    }
    currentSession = parsed;
    return parsed;
  } catch {
    return null;
  }
}

export function setDemoIdentity(identity: {
  id: string;
  name: string;
  role: UserRole;
}): void {
  demoIdentity = identity;
}

export function setDemoFunctionUnits(units: FunctionalUnit[]): void {
  demoFunctionUnits = units;
}

/** Headers for every API call:
 * - On server (typeof window === "undefined") returns {}.
 * - On client: Bearer token when signed in, otherwise demo X-OTS-User-* headers.
 * (API AUTH_MODE=optional accepts both). */
export function authHeaders(): Record<string, string> {
  if (typeof window === "undefined") {
    return {};
  }
  const session = getAuthSession();
  const headers: Record<string, string> = {};
  if (demoFunctionUnits.length > 0) {
    headers["X-OTS-Function-Units"] = demoFunctionUnits.join(",");
  }
  if (session) {
    headers.Authorization = `Bearer ${session.accessToken}`;
    return headers;
  }
  headers["X-OTS-User-Id"] = demoIdentity.id;
  headers["X-OTS-User-Name"] = demoIdentity.name;
  headers["X-OTS-User-Role"] = demoIdentity.role;
  return headers;
}

export { ACCESS_TOKEN_COOKIE, headersFromCookieToken } from "@/lib/auth/auth-headers";
