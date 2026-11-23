import { apiFetch } from "@/lib/api/backend";
import type { Industry, IndustryProfile } from "@/lib/types";

export const profilesService = {
  async list(): Promise<Record<Industry, IndustryProfile>> {
    return apiFetch<Record<Industry, IndustryProfile>>("/api/v1/profiles");
  },

  async get(industry: Industry): Promise<IndustryProfile> {
    return apiFetch<IndustryProfile>(`/api/v1/profiles/${industry}`);
  },
};
