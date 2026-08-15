import { apiFetch } from "@/lib/api/backend";
import type { RealityReport, ValueStreamType } from "@/lib/types";

/** Baseline vs reality vs teleology compare. API-only. */
export const realityService = {
  getReport(
    engagementId: string,
    streamType: ValueStreamType,
  ): Promise<RealityReport> {
    return apiFetch<RealityReport>(
      `/api/v1/reality/${engagementId}/${streamType}`,
    );
  },
};
