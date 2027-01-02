import { BackendApiError } from "@/lib/api/backend";
import { workspaceLoadKind } from "@/lib/api/workspace-load";
import { writeFailure } from "@/lib/people/write-failure";
import type {
  Application,
  Inventory,
  Platform,
  PlatformFacts,
} from "@/lib/types";

/** `unavailable` is not an empty list: nothing was read. */
export type InventoryView =
  | { kind: "loading" }
  | { kind: "auth" }
  | { kind: "error" }
  | ({ kind: "ok" } & Inventory);

/** The first day the API takes for "in use since". */
export const EARLIEST_DATE = "1950-01-01"; // inventory_router._EARLIEST
export const NAME_LENGTH = 120; // inventory_store.NAME_LENGTH

const ASK_CHOICES = 8;
const REMOVED = "Removed application"; // inventory_store.REMOVED

/** A list that was read stays when the next read fails, unless it was refused. */
export function afterFailedRead(
  shown: InventoryView,
  error: unknown,
): InventoryView {
  const refused =
    error instanceof BackendApiError && error.status >= 400 && error.status < 500;
  return shown.kind === "ok" && !refused
    ? shown
    : { kind: workspaceLoadKind(error) };
}

/** Why the applications on a step were not changed. */
export function tagFailure(error: unknown): string {
  return writeFailure(error, "this step, or your access to it, is gone").message;
}

/** What to call an application on a step. Never its id. */
export function applicationName(view: InventoryView, id: string): string {
  if (view.kind !== "ok") {
    return view.kind === "loading" ? "Loading…" : "Name unavailable";
  }
  const known = [...view.applications, ...view.suggestions];
  return known.find((item) => item.id === id)?.name ?? REMOVED;
}

/** An AI proposal without what was removed after it was made. */
export function stillOffered(view: InventoryView, ids: string[]): string[] {
  if (view.kind !== "ok") {
    return ids;
  }
  const known = [...view.applications, ...view.suggestions];
  return ids.filter((id) => known.some((item) => item.id === id));
}

/** Every application of the client, then suggestions while there is room. */
export function askChoices(view: Inventory): { id: string; name: string }[] {
  const room = Math.max(0, ASK_CHOICES - view.applications.length);
  return [...view.applications, ...view.suggestions.slice(0, room)];
}

/** Changes the first application on a step and keeps the others. */
export function withPrimary(ids: string[], next: string | null): string[] {
  const others = ids.slice(1).filter((id) => id !== next);
  return next === null ? others : [next, ...others];
}

/** Today where the person is, as `YYYY-MM-DD`. */
export function localDay(now: Date): string {
  const two = (value: number): string => String(value).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/** Whole years between two days, each `YYYY-MM-DD`. */
function wholeYears(since: string, today: string): number {
  const years = Number(today.slice(0, 4)) - Number(since.slice(0, 4));
  return today.slice(5) < since.slice(5) ? years - 1 : years;
}

/** How long something has been in use, and how sure that is. */
export function ageText(
  { inUseSince, inUseSinceApproximate }: PlatformFacts,
  today: string,
): string {
  if (inUseSince === null) {
    return "In use since: not known";
  }
  const years = wholeYears(inUseSince, today);
  const age =
    years < 1 ? "less than a year" : `${years} ${years === 1 ? "year" : "years"}`;
  if (inUseSinceApproximate) {
    // The day and the month are a guess then, so they are not shown.
    const about = years < 1 ? age : `about ${age}`;
    return `In use since about ${inUseSince.slice(0, 4)} (${about})`;
  }
  const day = new Intl.DateTimeFormat("en-GB", {
    dateStyle: "medium",
    timeZone: "UTC",
  }).format(new Date(`${inUseSince}T00:00:00Z`));
  return `In use since ${day} (${age})`;
}

export function ownerText(
  { ownerFunction, ownerContact }: PlatformFacts,
  functionLabel: (id: string) => string,
): string {
  const owner = [ownerFunction && functionLabel(ownerFunction), ownerContact]
    .filter(Boolean)
    .join(" · ");
  return `Owner: ${owner || "not known"}`;
}

export function originText({ origin }: PlatformFacts): string {
  if (origin === null) {
    return "Bought or built: not known";
  }
  return origin === "bought" ? "Bought" : "Built in-house";
}

/** What an application runs on, in the order of the client's list. */
export function platformText(
  { platformIds }: Application,
  platforms: Platform[],
): string {
  const names = platforms
    .filter((platform) => platformIds.includes(platform.id))
    .map((platform) => platform.name);
  return names.length > 0
    ? `Runs on: ${names.join(", ")}`
    : "Platform not known";
}

export const NOTHING_KNOWN: PlatformFacts = {
  name: "",
  ownerFunction: null,
  ownerContact: null,
  origin: null,
  inUseSince: null,
  inUseSinceApproximate: false,
};

/** Only what the person changed, so nothing else can be overwritten. */
export function changedFacts<Facts extends PlatformFacts>(
  opened: Facts,
  typed: Facts,
): Partial<Facts> {
  const keys = Object.keys(typed) as (keyof Facts)[];
  return Object.fromEntries(
    keys
      // As text, because the ids of the platforms are a list.
      .filter((key) => JSON.stringify(typed[key]) !== JSON.stringify(opened[key]))
      .map((key) => [key, typed[key]]),
  ) as Partial<Facts>;
}
