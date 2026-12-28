import { apiFetch } from "@/lib/api/backend";
import type { InitiativeFields } from "@/lib/initiatives/initiative-form";
import type { Initiative, SolutionOption, SolutionStatus } from "@/lib/types";

/** Solution options + initiative candidates drafted by the gap-bridge
 * agents. API-only — no mock fallback. */
export const solutionsService = {
  listOptions(
    engagementId: string,
    streamType?: string,
  ): Promise<SolutionOption[]> {
    const query = streamType ? `?stream_type=${streamType}` : "";
    return apiFetch<SolutionOption[]>(
      `/api/v1/solutions/${engagementId}/options${query}`,
    );
  },

  setOptionStatus(
    engagementId: string,
    optionId: string,
    status: SolutionStatus,
  ): Promise<SolutionOption> {
    return apiFetch<SolutionOption>(
      `/api/v1/solutions/${engagementId}/options/${optionId}/status`,
      { method: "POST", body: JSON.stringify({ status }) },
    );
  },

  listInitiatives(engagementId: string): Promise<Initiative[]> {
    return apiFetch<Initiative[]>(
      `/api/v1/solutions/${engagementId}/initiatives`,
    );
  },

  createInitiative(
    engagementId: string,
    fields: InitiativeFields,
  ): Promise<Initiative> {
    return apiFetch<Initiative>(
      `/api/v1/solutions/${engagementId}/initiatives`,
      { method: "POST", body: JSON.stringify(fields) },
    );
  },

  /** Refused with 409 when the row is no longer the `opened` version. */
  editInitiative(
    engagementId: string,
    opened: Initiative,
    changes: Partial<InitiativeFields>,
  ): Promise<Initiative> {
    return apiFetch<Initiative>(
      `/api/v1/solutions/${engagementId}/initiatives/${opened.id}`,
      {
        method: "PATCH",
        body: JSON.stringify({
          ...changes,
          expectedUpdatedAt: opened.updatedAt,
        }),
      },
    );
  },

  setInitiativeStatus(
    engagementId: string,
    initiativeId: string,
    status: SolutionStatus,
  ): Promise<Initiative> {
    return apiFetch<Initiative>(
      `/api/v1/solutions/${engagementId}/initiatives/${initiativeId}/status`,
      { method: "POST", body: JSON.stringify({ status }) },
    );
  },
};
