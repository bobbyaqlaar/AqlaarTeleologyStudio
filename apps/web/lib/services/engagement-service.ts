import { apiFetch } from "@/lib/api/backend";
import type {
  CreateEngagementInput,
  Engagement,
  EngagementProgress,
  Participant,
  PeopleSearch,
} from "@/lib/types";

function participantPath(id: string, userId: string): string {
  return `/api/v1/engagements/${id}/participants/${encodeURIComponent(userId)}`;
}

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

  /** People who signed in within 12 months and are not on this engagement. */
  async findPeople(id: string, search: string): Promise<PeopleSearch> {
    const query = new URLSearchParams({ search });
    return apiFetch<PeopleSearch>(`/api/v1/engagements/${id}/people?${query}`);
  },

  async addParticipant(id: string, person: Participant): Promise<Engagement> {
    return apiFetch<Engagement>(`/api/v1/engagements/${id}/participants`, {
      method: "POST",
      body: JSON.stringify(person),
    });
  },

  /** `expected` is the record the editor was opened on. The API refuses the
   * change if the stored one has moved on since. */
  async changeParticipant(
    id: string,
    { userId, ...fields }: Participant,
    expected: Participant,
  ): Promise<Engagement> {
    return apiFetch<Engagement>(participantPath(id, userId), {
      method: "PUT",
      body: JSON.stringify({ ...fields, expected }),
    });
  },

  async removeParticipant(id: string, userId: string): Promise<Engagement> {
    return apiFetch<Engagement>(participantPath(id, userId), {
      method: "DELETE",
    });
  },

  async delete(id: string): Promise<void> {
    return apiFetch<void>(`/api/v1/engagements/${id}`, { method: "DELETE" });
  },
};
