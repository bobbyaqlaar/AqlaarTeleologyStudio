import { NextResponse } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  type OidcTokenJson,
} from "./auth-headers";

function cookieFlags(maxAge: number): {
  httpOnly: true;
  sameSite: "lax";
  path: "/";
  secure: boolean;
  maxAge: number;
} {
  return {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    maxAge,
  };
}

export function applyTokenCookies(
  response: NextResponse,
  json: OidcTokenJson,
): void {
  if (json.access_token) {
    response.cookies.set(
      ACCESS_TOKEN_COOKIE,
      json.access_token,
      cookieFlags(json.expires_in ?? 300),
    );
  }
  if (json.refresh_token) {
    response.cookies.set(
      REFRESH_TOKEN_COOKIE,
      json.refresh_token,
      cookieFlags(json.refresh_expires_in ?? 1800),
    );
  }
}

export function clearTokenCookies(response: NextResponse): void {
  response.cookies.set(ACCESS_TOKEN_COOKIE, "", cookieFlags(0));
  response.cookies.set(REFRESH_TOKEN_COOKIE, "", cookieFlags(0));
}

