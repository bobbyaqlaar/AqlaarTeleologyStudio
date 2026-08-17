import { apiFetch } from "@/lib/api/backend";
import { withApiFallback } from "@/lib/api/with-api-fallback";
import { updateEngagementConfig as updateMockEngagementConfig } from "@/lib/mock/store";
import type { Engagement, UpdateEngagementConfigInput } from "@/lib/types";

export const engagementConfigService = {
  async update(
    engagementId: string,
    input: UpdateEngagementConfigInput,
  ): Promise<Engagement | null> {
    return withApiFallback(
      () =>
        apiFetch<Engagement>(`/api/v1/engagements/${engagementId}/config`, {
          method: "PATCH",
          body: JSON.stringify(input),
        }),
      () => updateMockEngagementConfig(engagementId, input) ?? null,
    );
  },
};
