import { NextResponse } from "next/server";
import { endpointOr } from "@/lib/config/endpoints";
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

export async function exchangeRefreshToken(
  refreshToken: string,
): Promise<{
  ok: boolean;
  status: number;
  json: OidcTokenJson;
  text: string;
}> {
  const issuer = endpointOr(
    process.env.NEXT_PUBLIC_OTS_OIDC_ISSUER,
    "services.keycloak.issuer",
  );
  const clientId =
    process.env.NEXT_PUBLIC_OTS_OIDC_CLIENT_ID ?? "ots-web";
  const response = await fetch(`${issuer}/protocol/openid-connect/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "refresh_token",
      client_id: clientId,
      refresh_token: refreshToken,
    }),
  });
  const text = await response.text();
  let json: OidcTokenJson = {};
  try {
    json = JSON.parse(text) as OidcTokenJson;
  } catch {
    json = {};
  }
  return { ok: response.ok, status: response.status, json, text };
}

