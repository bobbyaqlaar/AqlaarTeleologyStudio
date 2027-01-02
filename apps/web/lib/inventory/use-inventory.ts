"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { afterFailedRead, type InventoryView } from "@/lib/inventory/inventory";
import { inventoryService } from "@/lib/services/inventory-service";

/** This client's applications and platforms, read again when the window gets the focus. */
export function useInventory(engagementId: string): {
  inventory: InventoryView;
  reloadInventory: () => Promise<void>;
} {
  const [inventory, setInventory] = useState<InventoryView>({ kind: "loading" });
  const latest = useRef(0);

  const reloadInventory = useCallback(async (): Promise<void> => {
    latest.current += 1;
    const request = latest.current;
    let next: (shown: InventoryView) => InventoryView;
    try {
      const read = await inventoryService.get(engagementId);
      next = () => ({ kind: "ok", ...read });
    } catch (error: unknown) {
      next = (shown) => afterFailedRead(shown, error);
    }
    if (request === latest.current) {
      setInventory(next);
    }
  }, [engagementId]);

  useEffect(() => {
    const read = (): void => void reloadInventory();
    const timer = window.setTimeout(read, 0);
    window.addEventListener("focus", read);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("focus", read);
    };
  }, [reloadInventory]);

  return { inventory, reloadInventory };
}
