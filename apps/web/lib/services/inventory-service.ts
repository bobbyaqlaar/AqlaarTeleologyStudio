import { apiFetch } from "@/lib/api/backend";
import type {
  ApplicationFacts,
  Inventory,
  InventoryList,
  Platform,
  PlatformFacts,
} from "@/lib/types";

/** What each list takes. */
interface Facts {
  applications: ApplicationFacts;
  platforms: PlatformFacts;
}

function path(engagementId: string, list: InventoryList, id?: string): string {
  const base = `/api/v1/inventory/${engagementId}/${list}`;
  return id === undefined ? base : `${base}/${encodeURIComponent(id)}`;
}

/** The applications and platforms of a client (PB-108). Failed requests throw. */
export const inventoryService = {
  get(engagementId: string): Promise<Inventory> {
    return apiFetch<Inventory>(`/api/v1/inventory/${engagementId}`);
  },

  add<List extends InventoryList>(
    engagementId: string,
    list: List,
    facts: Facts[List],
  ): Promise<Platform> {
    return apiFetch<Platform>(path(engagementId, list), {
      method: "POST",
      body: JSON.stringify(facts),
    });
  },

  /** Refused with 409 when the row is no longer the `opened` version. */
  edit<List extends InventoryList>(
    engagementId: string,
    list: List,
    opened: Platform,
    changes: Partial<Facts[List]>,
  ): Promise<Platform> {
    return apiFetch<Platform>(path(engagementId, list, opened.id), {
      method: "PATCH",
      body: JSON.stringify({ ...changes, expectedUpdatedAt: opened.updatedAt }),
    });
  },

  remove(engagementId: string, list: InventoryList, id: string): Promise<void> {
    return apiFetch<void>(path(engagementId, list, id), { method: "DELETE" });
  },
};
