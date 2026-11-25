export interface DraftStampStore {
  read(key: string): number | null;
  write(key: string, at: number): void;
}

export interface DraftStampStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

const STORAGE_PREFIX = "ots-draft:";

/** True when this caller may start a draft. A false return does not start one. */
export function claimDraftRun(
  key: string,
  now: number,
  windowMs: number,
  store: DraftStampStore,
): boolean {
  const last = store.read(key);
  if (last !== null && now - last < windowMs) {
    return false;
  }
  store.write(key, now);
  return true;
}

export function createDraftStampStore(
  storage: DraftStampStorage | null,
): DraftStampStore {
  const memory = new Map<string, number>();
  return {
    read(key: string): number | null {
      const remembered = memory.get(key) ?? null;
      if (!storage) {
        return remembered;
      }
      const raw = storage.getItem(`${STORAGE_PREFIX}${key}`);
      const parsed = raw === null ? Number.NaN : Number(raw);
      const stored = Number.isFinite(parsed) ? parsed : null;
      if (remembered === null) {
        return stored;
      }
      if (stored === null) {
        return remembered;
      }
      return Math.max(remembered, stored);
    },
    write(key: string, at: number): void {
      memory.set(key, at);
      if (!storage) {
        return;
      }
      try {
        storage.setItem(`${STORAGE_PREFIX}${key}`, String(at));
      } catch {
        // A full store does not block the page. The in-memory stamp still holds.
      }
    },
  };
}
