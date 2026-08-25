import { NextResponse, type NextRequest } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  REFRESHED_ACCESS_HEADER,
} from "@/lib/auth/auth-headers";
import {
  applyTokenCookies,
  exchangeRefreshToken,
} from "@/lib/auth/token-cookies";

export async function middleware(
  request: NextRequest,
): Promise<NextResponse> {
  if (request.nextUrl.pathname.startsWith("/api/auth")) {
    return NextResponse.next();
  }

  if (request.method !== "GET" && request.method !== "HEAD") {
    return NextResponse.next();
  }

  if (request.cookies.get(ACCESS_TOKEN_COOKIE)?.value) {
    return NextResponse.next();
  }

  const refresh = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
  if (!refresh) {
    return NextResponse.next();
  }

  const result = await exchangeRefreshToken(refresh);
  if (!result.ok) {
    return NextResponse.next();
  }

  const requestHeaders = new Headers(request.headers);
  const accessToken = result.json.access_token;
  if (accessToken) {
    requestHeaders.set(REFRESHED_ACCESS_HEADER, accessToken);
  }
  const next = NextResponse.next({ request: { headers: requestHeaders } });
  applyTokenCookies(next, result.json);
  return next;
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
