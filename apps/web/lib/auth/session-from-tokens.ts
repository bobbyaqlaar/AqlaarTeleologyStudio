import type { UserRole } from "@/lib/types";
import type { AuthSession } from "@/lib/auth/session";

const OTS_ROLES = ["administrator", "stakeholder", "consultant"] as const;

export function otsRoleFromRealmRoles(roles: readonly string[]): UserRole {
  const role = OTS_ROLES.find((candidate) => roles.includes(candidate));
  if (!role) {
    throw new Error("Token has no OTS role");
  }
  return role;
}

function decodeJwtPayload(token: string): Record<string, unknown> {
  const payload = token.split(".")[1];
  if (!payload) {
    return {};
  }

  const normalized = payload.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized.padEnd(Math.ceil(normalized.length / 4) * 4, "=");
  return JSON.parse(atob(padded)) as Record<string, unknown>;
}

export function sessionFromTokenResponse(
  tokens: {
    access_token: string;
    id_token?: string;
    expires_in: number;
  },
  previous?: AuthSession | null,
): AuthSession {
  const claims = decodeJwtPayload(tokens.access_token);
  const realmRoles =
    ((claims.realm_access as { roles?: string[] } | undefined)?.roles ?? []);
  const role = otsRoleFromRealmRoles(realmRoles);

  return {
    accessToken: tokens.access_token,
    idToken: tokens.id_token ?? previous?.idToken,
    expiresAt: Date.now() + (tokens.expires_in - 30) * 1000,
    sub: (claims.sub as string) ?? "unknown",
    name:
      (claims.name as string) ??
      (claims.preferred_username as string) ??
      "Signed-in user",
    role,
  };
}
