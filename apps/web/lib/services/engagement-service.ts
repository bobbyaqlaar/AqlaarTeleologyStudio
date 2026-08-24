import { apiFetch } from "@/lib/api/backend";
import { withApiFallback } from "@/lib/api/with-api-fallback";
import {
  addEngagement,
  getEngagementById,
  getEngagementsSnapshot,
  removeEngagement,
} from "@/lib/mock/store";
import type {
  CreateEngagementInput,
  Engagement,
  EngagementProgress,
} from "@/lib/types";

/** Postgres-backed via FastAPI; falls back to the in-memory mock store when
 * the API is unreachable (UI-only dev mode). */
export const engagementService = {
  async list(): Promise<Engagement[]> {
    return withApiFallback(
      () => apiFetch<Engagement[]>("/api/v1/engagements"),
      () => getEngagementsSnapshot(),
    );
  },

  async get(id: string): Promise<Engagement | null> {
    return withApiFallback(
      () => apiFetch<Engagement>(`/api/v1/engagements/${id}`),
      () => getEngagementById(id) ?? null,
    );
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

  /** Per-step completion for the stepper. Mock fallback can only derive the
   * streams/review signals from the engagement object. */
  async getProgress(id: string): Promise<EngagementProgress> {
    return withApiFallback(
      () =>
        apiFetch<EngagementProgress>(`/api/v1/engagements/${id}/progress`),
      () => {
        const engagement = getEngagementById(id) ?? null;
        const loaded =
          engagement?.valueStreams.filter((s) => s.baselineLoaded) ?? [];
        return {
          streams: loaded.length > 0,
          process: false,
          ontology: false,
          teleology: false,
          connectors: false,
          review:
            loaded.length > 0 &&
            loaded.every((s) => s.approvalStatus === "approved"),
          firstLoadedStream: loaded[0]?.type ?? null,
        };
      },
    );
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
