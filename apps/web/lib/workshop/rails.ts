/**
 * Which of the presenter's three rails is on screen, and at which widths.
 *
 * F16: the Ask rail carried `xl:block`, so below 1280px — a projector — the
 * prompt engine that drives the facilitation was hidden with no control
 * anywhere that could bring it back. The agenda rail had the same defect one
 * breakpoint lower (`lg:block`). The parking lot has always been toggle-only
 * and has always opened at full width, at any size.
 *
 * The rule, in one place so the component holds no copy of it: at most one
 * rail is ever OPENED by the facilitator, and an opened rail is on screen at
 * every width. A rail that is not the opened one yields the stage until 2xl
 * (1536px), where 224 + 320px of rails and a stage all fit. With nothing
 * opened every rail keeps exactly the behaviour it had before this slice.
 *
 * This is NOT PB-093 (projector-safe theme and large type), which stays open.
 */
export const WORKSHOP_RAILS = ["agenda", "ask", "parkingLot"] as const;

export type WorkshopRail = (typeof WORKSHOP_RAILS)[number];

/**
 * The Tailwind breakpoint at or above which a rail sits beside the stage
 * without being asked for. `null` means toggle-only.
 */
const DEFAULT_AT: Record<WorkshopRail, string | null> = {
  agenda: "lg",
  ask: "xl",
  parkingLot: null,
};

/**
 * The visibility classes for one rail's `<aside>`. The literals here are what
 * Tailwind's source scan picks up, so they stay literals: `block`, `hidden`,
 * `hidden lg:block`, `hidden xl:block`, `hidden 2xl:block`.
 */
export function railVisibilityClass(
  rail: WorkshopRail,
  opened: WorkshopRail | null,
): string {
  if (opened === rail) {
    return "block";
  }
  const defaultAt = DEFAULT_AT[rail];
  if (defaultAt === null) {
    return "hidden";
  }
  if (opened === null) {
    return defaultAt === "lg" ? "hidden lg:block" : "hidden xl:block";
  }
  return "hidden 2xl:block";
}

/** Clicking a rail's header control: open it, or close it if it is the open one. */
export function nextOpenRail(
  opened: WorkshopRail | null,
  clicked: WorkshopRail,
): WorkshopRail | null {
  return opened === clicked ? null : clicked;
}
