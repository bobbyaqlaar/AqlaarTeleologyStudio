import { apiFetch } from "@/lib/api/backend";
import { withApiFallback } from "@/lib/api/with-api-fallback";
import { addEngagement, removeEngagement } from "@/lib/mock/store";
import type {
  CreateEngagementInput,
  Engagement,
  EngagementProgress,
} from "@/lib/types";

/** Postgres-backed via FastAPI. List/get/progress throw on failed HTTP
 * responses so named load states can fire. Create/delete still fall back
 * to the in-memory store. */
export const engagementService = {
  async list(): Promise<Engagement[]> {
    return apiFetch<Engagement[]>("/api/v1/engagements");
  },

  async get(id: string): Promise<Engagement | null> {
    return apiFetch<Engagement>(`/api/v1/engagements/${id}`);
  },

  async create(input: CreateEngagementInput): Promise<Engagement> {
    return withApiFallback(
      () =>
        apiFetch<Engagement>("/api/v1/engagements", {
          method: "POST",
          body: JSON.stringify(input),
        }),
      () => addEngagement(input),
    );
  },

  /** Per-step completion for the stepper. Throws on failed HTTP responses. */
  async getProgress(id: string): Promise<EngagementProgress> {
    return apiFetch<EngagementProgress>(`/api/v1/engagements/${id}/progress`);
  },

  async delete(id: string): Promise<void> {
    return withApiFallback(
      () => apiFetch<void>(`/api/v1/engagements/${id}`, { method: "DELETE" }),
      () => {
        removeEngagement(id);
      },
    );
  },
};
