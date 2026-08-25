import { NextRequest, NextResponse } from "next/server";
import { REFRESH_TOKEN_COOKIE } from "@/lib/auth/auth-headers";
import {
  applyTokenCookies,
  clearTokenCookies,
  exchangeRefreshToken,
} from "@/lib/auth/token-cookies";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const refreshToken = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
  if (!refreshToken) {
    const next = NextResponse.json(
      { error: "missing_refresh_token" },
      { status: 401 },
    );
    clearTokenCookies(next);
    return next;
  }
  const result = await exchangeRefreshToken(refreshToken);
  const next = new NextResponse(result.text, {
    status: result.status,
    headers: {
      "Content-Type": "application/json",
    },
  });
  if (result.ok) {
    applyTokenCookies(next, result.json);
  } else {
    clearTokenCookies(next);
  }
  return next;
}

