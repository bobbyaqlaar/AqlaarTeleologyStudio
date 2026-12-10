/** Plan S15 — F9. One BPMN command is not one save.
 *
 * bpmn-js fires `commandStack.changed` for every command — a move, a rename, a
 * connection — so `bpmn-editor.tsx`'s handleChanged used to hand the whole
 * diagram to the workspace dozens of times during one drag, and the workspace
 * turned each one into a PUT, a gap analysis and an audit row.
 *
 * This coalescer is the pure half: it holds the latest payload, writes once on
 * a trailing edge, and never lets two writes be in flight at the same time
 * (`no-double-submit`). Timers are injected so a test drives the clock instead
 * of waiting on it.
 *
 * **Where control goes when the restore itself races a new command**
 * (`when-the-fallback-fails`). A failed write asks the caller to put the last
 * **server-acknowledged** XML back on screen — never the last keystroke, which
 * is what the un-coalesced handler restored. But if the consultant has kept
 * editing and a newer command is already queued, restoring would throw that
 * newer work away to undo a write nobody can see. So the failure reports
 * `{ kind: "keep" }` instead: the screen keeps the newer diagram, the queued
 * write runs next, and the banner still names the failure. The same `keep` is
 * reported when the very first write fails and the server has acknowledged
 * nothing yet — there is no earlier state to return to.
 */

export const XML_SAVE_DEBOUNCE_MS = 750;

export type TimerHandle = unknown;

/** What the screen should do with a write that failed. */
export type XmlRestore =
  | { kind: "restore"; xml: string }
  | { kind: "keep"; reason: "newer-command-queued" | "no-acknowledged-xml" };

export interface XmlSaveCoalescerOptions {
  /** Performs the write. Rejects to signal failure. */
  save: (xml: string) => Promise<void>;
  /** Trailing-edge window. Defaults to XML_SAVE_DEBOUNCE_MS. */
  waitMs?: number;
  /** The server took this XML; it becomes the restore point. */
  onSaved?: (xml: string) => void;
  /** The write failed. See the module note on `restore`. */
  onFailed?: (error: unknown, restore: XmlRestore) => void;
  setTimer?: (fn: () => void, ms: number) => TimerHandle;
  clearTimer?: (handle: TimerHandle) => void;
}

export interface XmlSaveCoalescer {
  /** Record a command. The write happens once the window closes. */
  submit: (xml: string) => void;
  /** Drop a command whose window has not closed yet. */
  cancel: () => void;
  /** True while a write is out. */
  readonly inFlight: boolean;
  /** True while a command is waiting for the window or for the write ahead. */
  readonly queued: boolean;
  /** The last XML the server acknowledged, if any. */
  readonly acknowledged: string | undefined;
}

export function createXmlSaveCoalescer(
  options: XmlSaveCoalescerOptions,
): XmlSaveCoalescer {
  const waitMs = options.waitMs ?? XML_SAVE_DEBOUNCE_MS;
  const setTimer =
    options.setTimer ??
    ((fn: () => void, ms: number): TimerHandle => setTimeout(fn, ms));
  const clearTimer =
    options.clearTimer ??
    ((handle: TimerHandle): void => {
      clearTimeout(handle as ReturnType<typeof setTimeout>);
    });

  let timer: TimerHandle | null = null;
  let pending: string | null = null;
  let inFlight = false;
  let acknowledged: string | undefined;

  function disarm(): void {
    if (timer !== null) {
      clearTimer(timer);
      timer = null;
    }
  }

  function run(): void {
    if (pending === null || inFlight) {
      return;
    }
    const xml = pending;
    pending = null;
    inFlight = true;

    void options.save(xml).then(
      () => {
        inFlight = false;
        acknowledged = xml;
        options.onSaved?.(xml);
        drain();
      },
      (error: unknown) => {
        inFlight = false;
        options.onFailed?.(error, restoreFor());
        drain();
      },
    );
  }

  function restoreFor(): XmlRestore {
    if (pending !== null) {
      return { kind: "keep", reason: "newer-command-queued" };
    }
    if (acknowledged === undefined) {
      return { kind: "keep", reason: "no-acknowledged-xml" };
    }
    return { kind: "restore", xml: acknowledged };
  }

  /** A command that arrived while the write was out, and whose own window has
   * already closed, writes now rather than waiting for another command. */
  function drain(): void {
    if (pending !== null && timer === null) {
      run();
    }
  }

  return {
    submit(xml: string): void {
      pending = xml;
      disarm();
      timer = setTimer(() => {
        timer = null;
        run();
      }, waitMs);
    },
    cancel(): void {
      disarm();
      pending = null;
    },
    get inFlight(): boolean {
      return inFlight;
    },
    get queued(): boolean {
      return pending !== null;
    },
    get acknowledged(): string | undefined {
      return acknowledged;
    },
  };
}
