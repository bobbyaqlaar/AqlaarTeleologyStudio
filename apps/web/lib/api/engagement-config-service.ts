import { apiFetch } from "@/lib/api/backend";
import type { Engagement, UpdateEngagementConfigInput } from "@/lib/types";

export const engagementConfigService = {
  async update(
    engagementId: string,
    input: UpdateEngagementConfigInput,
  ): Promise<Engagement | null> {
    return apiFetch<Engagement>(`/api/v1/engagements/${engagementId}/config`, {
      method: "PATCH",
      body: JSON.stringify(input),
    });
  },
};
