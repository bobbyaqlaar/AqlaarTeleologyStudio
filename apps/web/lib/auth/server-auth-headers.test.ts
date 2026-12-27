import * as nodeModule from "node:module";
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ACCESS_TOKEN_COOKIE,
  REFRESHED_ACCESS_HEADER,
} from "./auth-headers";
import { serverAuthHeaders } from "./server-auth-headers";

type CookieStore = {
  get: (name: string) => { value: string } | undefined;
};

type HeaderStore = {
  get: (name: string) => string | null;
};

type HeaderMocks = {
  __otsAuthCookies: CookieStore;
  __otsAuthHeaders: HeaderStore;
};

type ResolveResult = { url: string; shortCircuit?: boolean };

/** Node has this since 22.15; the installed `@types/node` 20 does not say so. */
type SyncHooks = {
  registerHooks: (hooks: {
    resolve: (
      specifier: string,
      context: object,
      nextResolve: (specifier: string, context: object) => ResolveResult,
    ) => ResolveResult;
  }) => void;
};

(nodeModule as unknown as SyncHooks).registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier === "next/headers") {
      return {
        url:
          "data:text/javascript," +
          encodeURIComponent(`
export async function cookies() {
  return globalThis.__otsAuthCookies;
}
export async function headers() {
  return globalThis.__otsAuthHeaders;
}
`),
        shortCircuit: true,
      };
    }
    return nextResolve(specifier, context);
  },
});

function setHeaderMocks(
  cookie: string | undefined,
  refreshed: string | null,
): void {
  const g = globalThis as typeof globalThis & HeaderMocks;
  g.__otsAuthCookies = {
    get: (name: string) =>
      name === ACCESS_TOKEN_COOKIE && cookie
        ? { value: cookie }
        : undefined,
  };
  g.__otsAuthHeaders = {
    get: (name: string) =>
      name === REFRESHED_ACCESS_HEADER ? refreshed : null,
  };
}

test("serverAuthHeaders uses access cookie when present", async () => {
  setHeaderMocks("cookie-token", "header-token");
  assert.deepEqual(await serverAuthHeaders(), {
    Authorization: "Bearer cookie-token",
  });
});

test("serverAuthHeaders falls back to REFRESHED_ACCESS_HEADER", async () => {
  setHeaderMocks(undefined, "header-token");
  assert.deepEqual(await serverAuthHeaders(), {
    Authorization: "Bearer header-token",
  });
});

test("serverAuthHeaders empty without cookie or header", async () => {
  setHeaderMocks(undefined, null);
  assert.deepEqual(await serverAuthHeaders(), {});
});
