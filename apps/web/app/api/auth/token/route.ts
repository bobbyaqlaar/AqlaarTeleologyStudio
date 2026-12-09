import { NextRequest, NextResponse } from "next/server";
import { applyTokenCookies } from "@/lib/auth/token-cookies";
import type { OidcTokenJson } from "@/lib/auth/auth-headers";
import { endpointOr } from "@/lib/config/endpoints";

const ISSUER = endpointOr(
  process.env.NEXT_PUBLIC_OTS_OIDC_ISSUER,
  "services.keycloak.issuer",
);

/** Server-side proxy for the OIDC token endpoint — avoids browser CORS to Keycloak. */
export async function POST(request: NextRequest): Promise<NextResponse> {
  const body = await request.text();
  const response = await fetch(`${ISSUER}/protocol/openid-connect/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  const text = await response.text();
  const next = new NextResponse(text, {
    status: response.status,
    headers: {
      "Content-Type": response.headers.get("Content-Type") ?? "application/json",
    },
  });
  if (response.ok) {
    try {
      const json = JSON.parse(text) as OidcTokenJson;
      // apply helper to set access + refresh cookies when present
      applyTokenCookies(next, json);
    } catch {
      // keep raw body
    }
  }
  return next;
}
