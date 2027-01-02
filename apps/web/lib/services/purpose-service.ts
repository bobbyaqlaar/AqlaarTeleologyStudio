import { apiFetch } from "@/lib/api/backend";
import type { ClientPurpose, ClientPurposeWrite } from "@/lib/types";

/** The client's own purpose (PB-109). Failed requests throw. */
export const purposeService = {
  /** Null when nobody has written it yet. */
  get(engagementId: string): Promise<ClientPurpose | null> {
    return apiFetch<ClientPurpose | null>(
      `/api/v1/verdicts/${engagementId}/purpose`,
    );
  },

  /** Refused with 409 when it is no longer the version that was opened. */
  write(
    engagementId: string,
    purpose: ClientPurposeWrite,
  ): Promise<ClientPurpose> {
    return apiFetch<ClientPurpose>(`/api/v1/verdicts/${engagementId}/purpose`, {
      method: "PUT",
      body: JSON.stringify(purpose),
    });
  },
};
