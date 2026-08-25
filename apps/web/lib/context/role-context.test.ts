import assert from "node:assert/strict";
import { test } from "node:test";
import type { AuthSession } from "@/lib/auth/session";
import { roleFromSession } from "./role-context";

test("roleFromSession falls back to consultant when session missing", () => {
  assert.equal(roleFromSession(null), "consultant");
});

test("roleFromSession keeps session role when present", () => {
  const session: AuthSession = {
    accessToken: "access-token",
    idToken: "id-token",
    expiresAt: 1,
    sub: "user-1",
    name: "Jordan",
    role: "stakeholder",
  };

  assert.equal(roleFromSession(session), "stakeholder");
});
