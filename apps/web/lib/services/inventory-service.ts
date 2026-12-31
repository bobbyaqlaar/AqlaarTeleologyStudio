import { apiFetch } from "@/lib/api/backend";
import type { Application, ApplicationFacts, Inventory } from "@/lib/types";

function applicationPath(engagementId: string, id: string): string {
  return `/api/v1/inventory/${engagementId}/applications/${encodeURIComponent(id)}`;
}

/** The applications a client runs (PB-108). Failed requests throw. */
export const inventoryService = {
  get(engagementId: string): Promise<Inventory> {
    return apiFetch<Inventory>(`/api/v1/inventory/${engagementId}`);
  },

  add(engagementId: string, facts: ApplicationFacts): Promise<Application> {
    return apiFetch<Application>(
      `/api/v1/inventory/${engagementId}/applications`,
      { method: "POST", body: JSON.stringify(facts) },
    );
  },

  /** Refused with 409 when the row is no longer the `opened` version. */
  edit(
    engagementId: string,
    opened: Application,
    changes: Partial<ApplicationFacts>,
  ): Promise<Application> {
    return apiFetch<Application>(applicationPath(engagementId, opened.id), {
      method: "PATCH",
      body: JSON.stringify({ ...changes, expectedUpdatedAt: opened.updatedAt }),
    });
  },

  remove(engagementId: string, id: string): Promise<void> {
    return apiFetch<void>(applicationPath(engagementId, id), {
      method: "DELETE",
    });
  },
};
