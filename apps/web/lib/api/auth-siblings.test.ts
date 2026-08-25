import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import { processModelService } from "@/lib/api/process-model-service";
import { connectorService } from "@/lib/services/connector-service";

class MemoryStorage implements Storage {
  private readonly store = new Map<string, string>();

  get length(): number {
    return this.store.size;
  }

  clear(): void {
    this.store.clear();
  }

  getItem(key: string): string | null {
    return this.store.get(key) ?? null;
  }

  key(index: number): string | null {
    return Array.from(this.store.keys())[index] ?? null;
  }

  removeItem(key: string): void {
    this.store.delete(key);
  }

  setItem(key: string, value: string): void {
    this.store.set(key, value);
  }
}

function installWindow(): () => void {
  const originalWindow = globalThis.window;
  const windowStub = {
    sessionStorage: new MemoryStorage(),
  } as unknown as Window & typeof globalThis;

  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: windowStub,
  });

  return () => {
    if (originalWindow === undefined) {
      Reflect.deleteProperty(globalThis, "window");
      return;
    }
    Object.defineProperty(globalThis, "window", {
      configurable: true,
      value: originalWindow,
    });
  };
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

test("connector preview rethrows 401", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input) => {
    if (String(input) === "/api/auth/refresh") {
      return jsonResponse(401, { error: "missing_refresh_token" });
    }
    return jsonResponse(401, { detail: "Bearer token required" });
  };

  try {
    await assert.rejects(
      () => connectorService.preview("eng-1", "jira", "o2c"),
      (err: unknown) => err instanceof BackendApiError && err.status === 401,
    );
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});

test("connector applyPreview rethrows 401", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input) => {
    if (String(input) === "/api/auth/refresh") {
      return jsonResponse(401, { error: "missing_refresh_token" });
    }
    return jsonResponse(401, { detail: "Bearer token required" });
  };

  try {
    await assert.rejects(
      () =>
        connectorService.applyPreview("eng-1", "jira", "o2c", {
          connectorType: "jira",
          streamType: "o2c",
          items: [],
          summary: { ready: 0, conflict: 0, unmapped: 0 },
        }),
      (err: unknown) => err instanceof BackendApiError && err.status === 401,
    );
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});

test("connector preview returns error payload on 5xx", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => jsonResponse(503, { detail: "Jira down" });

  try {
    const result = await connectorService.preview("eng-1", "jira", "o2c");
    assert.equal(result.error, "Jira down");
    assert.equal(result.items.length, 0);
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});

test("fetchGeneratedBpmn throws BackendApiError on 401", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input) => {
    if (String(input) === "/api/auth/refresh") {
      return jsonResponse(401, { error: "missing_refresh_token" });
    }
    return jsonResponse(401, { detail: "Bearer token required" });
  };

  try {
    await assert.rejects(
      () => processModelService.fetchGeneratedBpmn("eng-1", "o2c"),
      (err: unknown) => err instanceof BackendApiError && err.status === 401,
    );
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});
