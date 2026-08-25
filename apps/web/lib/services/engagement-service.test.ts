import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import { engagementService } from "@/lib/services/engagement-service";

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

test("engagement list throws on 5xx instead of returning seed cards", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => jsonResponse(503, { detail: "down" });

  try {
    await assert.rejects(
      () => engagementService.list(),
      (err: unknown) => err instanceof BackendApiError && err.status === 503,
    );
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});
