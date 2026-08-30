import assert from "node:assert/strict";
import { test } from "node:test";

import { BackendApiError } from "@/lib/api/backend";
import { engagementService } from "@/lib/services/engagement-service";
import { commentService, processService } from "@/lib/services/process-service";
import { teleologyService } from "@/lib/services/teleology-service";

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

async function assertThrows503(run: () => Promise<unknown>): Promise<void> {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => jsonResponse(503, { detail: "down" });

  try {
    await assert.rejects(
      run,
      (err: unknown) => err instanceof BackendApiError && err.status === 503,
    );
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
}

test("engagement list throws on 5xx instead of returning seed cards", async () => {
  await assertThrows503(() => engagementService.list());
});

test("engagement get throws on 5xx instead of returning seed engagement", async () => {
  await assertThrows503(() => engagementService.get("eng-1"));
});

test("teleology getMatrix throws on 5xx instead of returning seed matrix", async () => {
  await assertThrows503(() => teleologyService.getMatrix("eng-1"));
});

test("process load throws on 5xx instead of returning seed process state", async () => {
  await assertThrows503(() => processService.load("eng-1", "o2c"));
});

test("comment list throws on 5xx instead of returning sample comments", async () => {
  await assertThrows503(() => commentService.list("eng-1", "o2c"));
});

test("comment listOpen throws on 5xx instead of returning sample comments", async () => {
  await assertThrows503(() => commentService.listOpen("eng-1"));
});

test("engagement getProgress throws on 5xx instead of returning sample rings", async () => {
  await assertThrows503(() => engagementService.getProgress("eng-1"));
});

test("comment list throws on 401", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => jsonResponse(401, { detail: "no" });
  try {
    await assert.rejects(
      () => commentService.list("eng-1", "o2c"),
      (err: unknown) => err instanceof BackendApiError && err.status === 401,
    );
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});
