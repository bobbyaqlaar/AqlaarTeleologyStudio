import { NextRequest, NextResponse } from "next/server";
import { ACCESS_TOKEN_COOKIE } from "@/lib/auth/auth-headers";

const ISSUER =
  process.env.NEXT_PUBLIC_OTS_OIDC_ISSUER ??
  "http://localhost:8081/realms/ots";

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
      const json = JSON.parse(text) as {
        access_token?: string;
        expires_in?: number;
      };
      if (json.access_token) {
        next.cookies.set(ACCESS_TOKEN_COOKIE, json.access_token, {
          httpOnly: true,
          sameSite: "lax",
          path: "/",
          secure: process.env.NODE_ENV === "production",
          maxAge: json.expires_in ?? 300,
        });
      }
    } catch {
      // keep raw body
    }
  }
  return next;
}
