import {
  getAuthSession,
  getSessionGeneration,
  setAuthSession,
  type AuthSession,
} from "./session";
import { sessionFromTokenResponse } from "./session-from-tokens";

let inFlight: Promise<AuthSession | null> | null = null;

export function msUntilSessionRefresh(
  session: AuthSession,
  now = Date.now(),
): number {
  return Math.max(session.expiresAt - now - 15_000, 0);
}

export async function refreshSession(): Promise<AuthSession | null> {
  if (inFlight) {
    return inFlight;
  }

  const generation = getSessionGeneration();

  const applyIfCurrent = (session: AuthSession | null): AuthSession | null => {
    if (getSessionGeneration() !== generation) {
      return null;
    }
    setAuthSession(session);
    return session;
  };

  const request = (async (): Promise<AuthSession | null> => {
    try {
      const response = await fetch("/api/auth/refresh", { method: "POST" });
      if (!response.ok) {
        return applyIfCurrent(null);
      }

      const tokens = (await response.json()) as {
        access_token: string;
        id_token?: string;
        expires_in: number;
      };
      if (!tokens.access_token || !tokens.expires_in) {
        return applyIfCurrent(null);
      }

      const session = sessionFromTokenResponse(tokens, getAuthSession());
      return applyIfCurrent(session);
    } catch {
      return applyIfCurrent(null);
    }
  })();

  inFlight = (async (): Promise<AuthSession | null> => {
    try {
      return await request;
    } finally {
      inFlight = null;
    }
  })();

  return inFlight;
}
