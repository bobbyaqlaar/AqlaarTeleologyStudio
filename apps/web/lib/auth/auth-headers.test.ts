import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  headersFromCookieToken,
} from "./auth-headers";

test("cookie name is ots_access_token", () => {
  assert.equal(ACCESS_TOKEN_COOKIE, "ots_access_token");
});

test("refresh cookie name is ots_refresh_token", () => {
  assert.equal(REFRESH_TOKEN_COOKIE, "ots_refresh_token");
});

test("headersFromCookieToken empty without token", () => {
  assert.deepEqual(headersFromCookieToken(undefined), {});
});

test("headersFromCookieToken sets Bearer", () => {
  assert.deepEqual(headersFromCookieToken("abc"), {
    Authorization: "Bearer abc",
  });
});

import {
  authHeaders,
  ACCESS_TOKEN_COOKIE as ACCESS_TOKEN_COOKIE_REEXPORTED,
  headersFromCookieToken as headersFromCookieTokenReexported,
} from "./session";

test("session re-exports match and authHeaders server empty", () => {
  assert.equal(ACCESS_TOKEN_COOKIE, ACCESS_TOKEN_COOKIE_REEXPORTED);
  assert.deepEqual(
    headersFromCookieToken("xyz"),
    headersFromCookieTokenReexported("xyz"),
  );
  assert.deepEqual(authHeaders(), {});
});

