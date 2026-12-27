import { apiFetch } from "@/lib/api/backend";
import type { RealityReport } from "@/lib/types";

/** Baseline vs reality vs teleology compare. API-only. */
export const realityService = {
  getReport(
    engagementId: string,
    streamType: string,
  ): Promise<RealityReport> {
    return apiFetch<RealityReport>(
      `/api/v1/reality/${engagementId}/${streamType}`,
    );
  },
};
