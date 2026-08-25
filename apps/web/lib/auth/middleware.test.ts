import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { NextRequest } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  REFRESHED_ACCESS_HEADER,
} from "./auth-headers";
import { config, middleware } from "../../middleware";

const TOKEN_URL =
  "http://localhost:8081/realms/ots/protocol/openid-connect/token";

function requestWithCookies(
  path: string,
  cookies: Record<string, string>,
  method = "GET",
  extraHeaders: Record<string, string> = {},
): NextRequest {
  const cookieHeader = Object.entries(cookies)
    .map(([name, value]) => `${name}=${value}`)
    .join("; ");
  return new NextRequest(`http://localhost:3001${path}`, {
    method,
    headers: {
      ...(cookieHeader ? { cookie: cookieHeader } : {}),
      ...extraHeaders,
    },
  });
}

const SPOOFED_ACCESS_HEADERS = {
  [REFRESHED_ACCESS_HEADER]: "spoofed-bearer",
  "x-ots-probe": "keep-me",
};

function assertSpoofedHeaderStripped(response: {
  headers: { get(name: string): string | null };
}): void {
  assert.equal(response.headers.get("x-middleware-next"), "1");
  assert.equal(
    response.headers.get(`x-middleware-request-${REFRESHED_ACCESS_HEADER}`),
    null,
  );
  assert.equal(
    response.headers.get("x-middleware-request-x-ots-probe"),
    "keep-me",
  );
}

function installFetch(implementation: typeof globalThis.fetch): () => void {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = implementation;
  return () => {
    globalThis.fetch = originalFetch;
  };
}

let restoreFetch: (() => void) | undefined;

afterEach(() => {
  restoreFetch?.();
  restoreFetch = undefined;
});

test("matcher skips static assets", () => {
  assert.deepEqual(config.matcher, [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ]);
});

test("skips /api/auth without exchanging refresh", async () => {
  let fetchCalls = 0;
  restoreFetch = installFetch(async () => {
    fetchCalls += 1;
    return new Response("{}", { status: 200 });
  });
  const response = await middleware(
    requestWithCookies("/api/auth/refresh", {
      [REFRESH_TOKEN_COOKIE]: "refresh",
    }),
  );
  assert.equal(response.headers.get("x-middleware-next"), "1");
  assert.equal(
    response.headers.get(`x-middleware-request-${REFRESHED_ACCESS_HEADER}`),
    null,
  );
  assert.equal(fetchCalls, 0);
});

test("passes through when access cookie present", async () => {
  let fetchCalls = 0;
  restoreFetch = installFetch(async () => {
    fetchCalls += 1;
    return new Response("{}", { status: 200 });
  });
  const response = await middleware(
    requestWithCookies("/engagements", {
      [ACCESS_TOKEN_COOKIE]: "access",
      [REFRESH_TOKEN_COOKIE]: "refresh",
    }),
  );
  assert.equal(response.headers.get("x-middleware-next"), "1");
  assert.equal(fetchCalls, 0);
});

test("passes through when refresh cookie missing", async () => {
  let fetchCalls = 0;
  restoreFetch = installFetch(async () => {
    fetchCalls += 1;
    return new Response("{}", { status: 200 });
  });
  const response = await middleware(requestWithCookies("/engagements", {}));
  assert.equal(response.headers.get("x-middleware-next"), "1");
  assert.equal(fetchCalls, 0);
});

test("clears token cookies when refresh exchange fails", async () => {
  let fetchCalls = 0;
  restoreFetch = installFetch(async (input) => {
    fetchCalls += 1;
    assert.equal(String(input), TOKEN_URL);
    return new Response(JSON.stringify({ error: "invalid" }), { status: 401 });
  });
  const response = await middleware(
    requestWithCookies("/engagements", {
      [REFRESH_TOKEN_COOKIE]: "stale-refresh",
    }),
  );
  assert.equal(response.headers.get("x-middleware-next"), "1");
  assert.equal(
    response.headers.get(`x-middleware-request-${REFRESHED_ACCESS_HEADER}`),
    null,
  );
  assert.equal(response.cookies.get(ACCESS_TOKEN_COOKIE)?.maxAge, 0);
  assert.equal(response.cookies.get(REFRESH_TOKEN_COOKIE)?.maxAge, 0);
  assert.equal(fetchCalls, 1);
});

test("copies new access into same-request header and Set-Cookie", async () => {
  restoreFetch = installFetch(async (input, init) => {
    assert.equal(String(input), TOKEN_URL);
    assert.equal(init?.method, "POST");
    return new Response(
      JSON.stringify({
        access_token: "new-access",
        expires_in: 300,
        refresh_token: "new-refresh",
        refresh_expires_in: 1800,
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  });
  const response = await middleware(
    requestWithCookies("/engagements", {
      [REFRESH_TOKEN_COOKIE]: "old-refresh",
    }),
  );
  assert.equal(
    response.headers.get(`x-middleware-request-${REFRESHED_ACCESS_HEADER}`),
    "new-access",
  );
  assert.equal(response.cookies.get(ACCESS_TOKEN_COOKIE)?.value, "new-access");
  assert.equal(response.cookies.get(REFRESH_TOKEN_COOKIE)?.value, "new-refresh");
});

test("skips refresh on non-GET/HEAD", async () => {
  let fetchCalls = 0;
  restoreFetch = installFetch(async () => {
    fetchCalls += 1;
    return new Response("{}", { status: 200 });
  });
  const response = await middleware(
    requestWithCookies(
      "/engagements",
      { [REFRESH_TOKEN_COOKIE]: "refresh" },
      "POST",
    ),
  );
  assert.equal(response.headers.get("x-middleware-next"), "1");
  assert.equal(fetchCalls, 0);
});

test("strips spoofed REFRESHED_ACCESS_HEADER on every continue path", async () => {
  restoreFetch = installFetch(async () => {
    return new Response(JSON.stringify({ error: "invalid" }), { status: 401 });
  });

  const continueCases: Array<{
    path: string;
    cookies: Record<string, string>;
    method?: string;
  }> = [
    {
      path: "/api/auth/refresh",
      cookies: { [REFRESH_TOKEN_COOKIE]: "refresh" },
    },
    {
      path: "/engagements",
      cookies: {
        [ACCESS_TOKEN_COOKIE]: "access",
        [REFRESH_TOKEN_COOKIE]: "refresh",
      },
    },
    {
      path: "/engagements",
      cookies: { [ACCESS_TOKEN_COOKIE]: "access" },
      method: "HEAD",
    },
    { path: "/engagements", cookies: {} },
    {
      path: "/engagements",
      cookies: { [REFRESH_TOKEN_COOKIE]: "stale-refresh" },
    },
    {
      path: "/engagements",
      cookies: { [REFRESH_TOKEN_COOKIE]: "refresh" },
      method: "POST",
    },
  ];

  for (const continueCase of continueCases) {
    const response = await middleware(
      requestWithCookies(
        continueCase.path,
        continueCase.cookies,
        continueCase.method ?? "GET",
        SPOOFED_ACCESS_HEADERS,
      ),
    );
    assertSpoofedHeaderStripped(response);
  }
});

test("replaces spoofed REFRESHED_ACCESS_HEADER only after successful refresh", async () => {
  restoreFetch = installFetch(async () => {
    return new Response(
      JSON.stringify({
        access_token: "new-access",
        expires_in: 300,
        refresh_token: "new-refresh",
        refresh_expires_in: 1800,
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  });
  const response = await middleware(
    requestWithCookies(
      "/engagements",
      { [REFRESH_TOKEN_COOKIE]: "old-refresh" },
      "GET",
      { [REFRESHED_ACCESS_HEADER]: "spoofed-bearer" },
    ),
  );
  assert.equal(
    response.headers.get(`x-middleware-request-${REFRESHED_ACCESS_HEADER}`),
    "new-access",
  );
});

test("refreshes on HEAD document request", async () => {
  restoreFetch = installFetch(async () => {
    return new Response(
      JSON.stringify({ access_token: "head-access", expires_in: 300 }),
      { status: 200 },
    );
  });
  const response = await middleware(
    requestWithCookies(
      "/engagements",
      { [REFRESH_TOKEN_COOKIE]: "refresh" },
      "HEAD",
    ),
  );
  assert.equal(
    response.headers.get(`x-middleware-request-${REFRESHED_ACCESS_HEADER}`),
    "head-access",
  );
});
