import { NextResponse, type NextRequest } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  REFRESHED_ACCESS_HEADER,
} from "@/lib/auth/auth-headers";
import {
  applyTokenCookies,
  clearTokenCookies,
  exchangeRefreshToken,
} from "@/lib/auth/token-cookies";

function requestHeadersWithoutSpoof(request: NextRequest): Headers {
  const requestHeaders = new Headers(request.headers);
  requestHeaders.delete(REFRESHED_ACCESS_HEADER);
  return requestHeaders;
}

function nextWithoutSpoofedHeader(request: NextRequest): NextResponse {
  return NextResponse.next({
    request: { headers: requestHeadersWithoutSpoof(request) },
  });
}

export async function middleware(
  request: NextRequest,
): Promise<NextResponse> {
  if (request.nextUrl.pathname.startsWith("/api/auth")) {
    return nextWithoutSpoofedHeader(request);
  }

  if (request.method !== "GET" && request.method !== "HEAD") {
    return nextWithoutSpoofedHeader(request);
  }

  if (request.cookies.get(ACCESS_TOKEN_COOKIE)?.value) {
    return nextWithoutSpoofedHeader(request);
  }

  const refresh = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
  if (!refresh) {
    return nextWithoutSpoofedHeader(request);
  }

  const result = await exchangeRefreshToken(refresh);
  if (!result.ok) {
    const next = nextWithoutSpoofedHeader(request);
    clearTokenCookies(next);
    return next;
  }

  const requestHeaders = requestHeadersWithoutSpoof(request);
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
