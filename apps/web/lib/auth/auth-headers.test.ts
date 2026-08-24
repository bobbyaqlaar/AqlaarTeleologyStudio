import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ACCESS_TOKEN_COOKIE,
  headersFromCookieToken,
} from "./auth-headers";

test("cookie name is ots_access_token", () => {
  assert.equal(ACCESS_TOKEN_COOKIE, "ots_access_token");
});

test("headersFromCookieToken empty without token", () => {
  assert.deepEqual(headersFromCookieToken(undefined), {});
});

test("headersFromCookieToken sets Bearer", () => {
  assert.deepEqual(headersFromCookieToken("abc"), {
    Authorization: "Bearer abc",
  });
});

