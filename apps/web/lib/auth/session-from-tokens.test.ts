import assert from "node:assert/strict";
import { test } from "node:test";
import type { AuthSession } from "./session";
import { otsRoleFromRealmRoles, sessionFromTokenResponse } from "./session-from-tokens";

function base64UrlEncode(value: string): string {
  return Buffer.from(value, "utf8")
    .toString("base64")
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function createAccessToken(claims: Record<string, unknown>): string {
  const header = base64UrlEncode(JSON.stringify({ alg: "none", typ: "JWT" }));
  const payload = base64UrlEncode(JSON.stringify(claims));
  return `${header}.${payload}.signature`;
}

test("sessionFromTokenResponse builds consultant session from token claims", () => {
  const originalNow = Date.now;
  Date.now = () => 1_700_000_000_000;

  try {
    const session = sessionFromTokenResponse({
      access_token: createAccessToken({
        sub: "user-123",
        preferred_username: "alex",
        realm_access: { roles: ["consultant"] },
      }),
      id_token: "id-token-1",
      expires_in: 120,
    });

    assert.deepEqual(session, {
      accessToken: session.accessToken,
      idToken: "id-token-1",
      expiresAt: 1_700_000_090_000,
      sub: "user-123",
      name: "alex",
      role: "consultant",
    });
  } finally {
    Date.now = originalNow;
  }
});

test("sessionFromTokenResponse keeps prior id token and stakeholder role", () => {
  const originalNow = Date.now;
  Date.now = () => 2_000_000;

  try {
    const previous: AuthSession = {
      accessToken: "old-access",
      idToken: "old-id-token",
      expiresAt: 0,
      sub: "old-sub",
      name: "old-name",
      role: "consultant",
    };

    const session = sessionFromTokenResponse(
      {
        access_token: createAccessToken({
          sub: "stakeholder-1",
          name: "Jordan Lee",
          realm_access: { roles: ["stakeholder"] },
        }),
        expires_in: 45,
      },
      previous,
    );

    assert.equal(session.idToken, "old-id-token");
    assert.equal(session.name, "Jordan Lee");
    assert.equal(session.sub, "stakeholder-1");
    assert.equal(session.role, "stakeholder");
    assert.equal(session.expiresAt, 2_015_000);
  } finally {
    Date.now = originalNow;
  }
});

test("otsRoleFromRealmRoles refuses a token with no OTS role", () => {
  assert.equal(otsRoleFromRealmRoles(["administrator"]), "administrator");
  assert.equal(
    otsRoleFromRealmRoles(["consultant", "stakeholder"]),
    "stakeholder",
  );
  assert.throws(
    () => otsRoleFromRealmRoles(["offline_access", "default-roles-ots"]),
    /no OTS role/,
  );
});
