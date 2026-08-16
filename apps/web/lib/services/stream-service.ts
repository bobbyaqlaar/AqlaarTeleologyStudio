import { apiFetch } from "@/lib/api/backend";
import { loadBaselineForStream } from "@/lib/mock/store";
import type { Engagement, ValueStreamType } from "@/lib/types";

/** Postgres-backed via FastAPI; mock-store fallback for UI-only mode. */
export const streamService = {
  async loadBaseline(
    engagementId: string,
    streamType: ValueStreamType,
  ): Promise<Engagement | null> {
    try {
      return await apiFetch<Engagement>(
        `/api/v1/engagements/${engagementId}/streams/${streamType}/load-baseline`,
        { method: "POST" },
      );
    } catch {
      return loadBaselineForStream(engagementId, streamType) ?? null;
    }
  },
};
