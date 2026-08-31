import { apiFetch } from "@/lib/api/backend";
import type {
  CreateEngagementInput,
  Engagement,
  EngagementProgress,
} from "@/lib/types";

/** Postgres-backed via FastAPI. Reads and writes throw on failed HTTP
 * responses so named load states and save errors can fire. */
export const engagementService = {
  async list(): Promise<Engagement[]> {
    return apiFetch<Engagement[]>("/api/v1/engagements");
  },

  async get(id: string): Promise<Engagement | null> {
    return apiFetch<Engagement>(`/api/v1/engagements/${id}`);
  },

  async create(input: CreateEngagementInput): Promise<Engagement> {
    return apiFetch<Engagement>("/api/v1/engagements", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  /** Per-step completion for the stepper. Throws on failed HTTP responses. */
  async getProgress(id: string): Promise<EngagementProgress> {
    return apiFetch<EngagementProgress>(`/api/v1/engagements/${id}/progress`);
  },

  async delete(id: string): Promise<void> {
    return apiFetch<void>(`/api/v1/engagements/${id}`, { method: "DELETE" });
  },
};
