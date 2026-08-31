import { apiFetch } from "@/lib/api/backend";
import type { Engagement, ValueStreamType } from "@/lib/types";

/** Postgres-backed via FastAPI. Throws on failed HTTP responses. */
export const streamService = {
  async loadBaseline(
    engagementId: string,
    streamType: ValueStreamType,
  ): Promise<Engagement | null> {
    return apiFetch<Engagement>(
      `/api/v1/engagements/${engagementId}/streams/${streamType}/load-baseline`,
      { method: "POST" },
    );
  },
};
