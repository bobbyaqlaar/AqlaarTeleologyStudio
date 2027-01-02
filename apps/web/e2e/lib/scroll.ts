import type { Locator } from "@playwright/test";

/** Scrolls so that what comes after this is below the edge of the window. */
export function atTheBottom(item: Locator): Promise<void> {
  return item.evaluate((element) => element.scrollIntoView({ block: "end" }));
}
