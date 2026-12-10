/**
 * PB-125 — an ontology class action must always end in something said.
 *
 * `handlePromoteSeed` had exactly two ways to speak: the success line and the
 * catch. A request that never settles reaches neither, so a promote that the
 * server took 120 seconds to answer rendered as a disabled button and no
 * message — indistinguishable from a click that did nothing. These helpers
 * give the slow path a voice of its own, and give the handlers' guard exits
 * one too.
 *
 * Everything here is pure: the timer is injected, so the behaviour is tested
 * without a clock.
 */

export type OntologyActionKind = "map" | "unmap" | "promote" | "demote";

/** How long a class action may stay quiet before the screen says so. */
export const ONTOLOGY_SLOW_ACTION_MS = 8_000;

const PENDING: Record<OntologyActionKind, string> = {
  map: "Mapping…",
  unmap: "Removing…",
  promote: "Promoting…",
  demote: "Demoting…",
};

const GERUND: Record<OntologyActionKind, string> = {
  map: "Mapping the concept",
  unmap: "Removing the concept mapping",
  promote: "Promoting the seed",
  demote: "Demoting the seed",
};

const FAILURE: Record<OntologyActionKind, string> = {
  map: "Concept map failed.",
  unmap: "Unmap failed.",
  promote: "Promote failed.",
  demote: "Demote failed.",
};

const IMPERATIVE: Record<OntologyActionKind, string> = {
  map: "map a concept",
  unmap: "remove a concept mapping",
  promote: "promote a seed",
  demote: "demote a seed",
};

/** The label the acting control carries while the request is in flight. */
export function describePendingAction(kind: OntologyActionKind): string {
  return PENDING[kind];
}

/**
 * What the screen says when the server has not answered yet.
 *
 * Deliberately not "failed": the requests that provoked PB-125 took minutes
 * and then landed, so claiming failure would be a second wrong answer. This
 * says what is known and what is not.
 */
export function describeSlowAction(
  kind: OntologyActionKind,
  delayMs: number = ONTOLOGY_SLOW_ACTION_MS,
): string {
  return describeSlowWork(GERUND[kind], delayMs);
}

/**
 * The same sentence for work that is not a concept action (PB-127).
 *
 * Seven other handlers on this screen write to the same API and had the same
 * silence. They take a gerund — "Saving the class", "Linking the step" —
 * rather than growing `OntologyActionKind` with names for things that are not
 * concept actions.
 */
export function describeSlowWork(gerund: string, delayMs: number): string {
  const seconds = Math.round(delayMs / 1000);
  return (
    `${gerund} is taking longer than usual — the server has not answered ` +
    `in ${seconds} seconds. The change may still be saved; reload the graph to ` +
    `see where it got to.`
  );
}

/** The server's own words when it gave any, and a named fallback when not. */
export function describeActionFailure(
  kind: OntologyActionKind,
  detail?: string | null,
): string {
  const trimmed = detail?.trim();
  return trimmed ? trimmed : FAILURE[kind];
}

/** Why a guard refused, instead of returning without a word. */
export function describeActionRefused(
  kind: OntologyActionKind,
  reason: "no-selection" | "not-editable",
): string {
  if (reason === "no-selection") {
    return `Select a class before you ${IMPERATIVE[kind]}.`;
  }
  return `You cannot ${IMPERATIVE[kind]} on this class.`;
}

export interface SlowNoticeTimers {
  setTimer: (fn: () => void, ms: number) => unknown;
  clearTimer: (handle: unknown) => void;
}

export interface SlowNoticeOptions<T> {
  run: () => Promise<T>;
  /**
   * Called with the deadline that actually elapsed, so the wording cannot
   * drift from the timer: `describeSlowAction` takes the same number rather
   * than defaulting to one of its own.
   */
  onSlow: (elapsedMs: number) => void;
  delayMs?: number;
  timers: SlowNoticeTimers;
}

/**
 * Run a request and, if it has not settled by `delayMs`, say so once.
 *
 * The request is never abandoned: whichever way it settles replaces the notice
 * with the real outcome. `onSlow` is called at most once, and a throw from it
 * cannot take the action down — it is the reporting path, not the work.
 */
export async function runWithSlowNotice<T>({
  run,
  onSlow,
  delayMs = ONTOLOGY_SLOW_ACTION_MS,
  timers,
}: SlowNoticeOptions<T>): Promise<T> {
  let notified = false;
  const handle = timers.setTimer(() => {
    if (notified) {
      return;
    }
    notified = true;
    try {
      onSlow(delayMs);
    } catch {
      // The notice is how the slow path is reported. A broken notice must not
      // become a second failure on top of the one it was describing.
    }
  }, delayMs);
  try {
    return await run();
  } finally {
    timers.clearTimer(handle);
  }
}
