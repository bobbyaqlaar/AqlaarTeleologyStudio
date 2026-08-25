import assert from "node:assert/strict";
import { test } from "node:test";
import { NextResponse } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  REFRESHED_ACCESS_HEADER,
} from "./auth-headers";
import { applyTokenCookies, clearTokenCookies } from "./token-cookies";

test("refresh cookie name is ots_refresh_token", () => {
  assert.equal(REFRESH_TOKEN_COOKIE, "ots_refresh_token");
});

test("refreshed access header name", () => {
  assert.equal(REFRESHED_ACCESS_HEADER, "x-ots-refreshed-access");
});

test("applyTokenCookies sets access maxAge from expires_in and refresh from refresh_expires_in", () => {
  const response = new NextResponse(null, { status: 200 });
  applyTokenCookies(response, {
    access_token: "acc",
    expires_in: 300,
    refresh_token: "ref",
    refresh_expires_in: 1800,
  });
  const access = response.cookies.get(ACCESS_TOKEN_COOKIE);
  const refresh = response.cookies.get(REFRESH_TOKEN_COOKIE);
  assert.equal(access?.value, "acc");
  assert.equal(access?.maxAge, 300);
  assert.equal(refresh?.value, "ref");
  assert.equal(refresh?.maxAge, 1800);
});

test("applyTokenCookies refresh maxAge falls back to 1800", () => {
  const response = new NextResponse(null, { status: 200 });
  applyTokenCookies(response, {
    access_token: "acc",
    expires_in: 300,
    refresh_token: "ref",
  });
  assert.equal(response.cookies.get(REFRESH_TOKEN_COOKIE)?.maxAge, 1800);
});

test("clearTokenCookies maxAge 0 both cookies", () => {
  const response = new NextResponse(null, { status: 204 });
  clearTokenCookies(response);
  assert.equal(response.cookies.get(ACCESS_TOKEN_COOKIE)?.maxAge, 0);
  assert.equal(response.cookies.get(REFRESH_TOKEN_COOKIE)?.maxAge, 0);
});

