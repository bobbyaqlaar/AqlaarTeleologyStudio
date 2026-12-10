import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import {
  XML_SAVE_DEBOUNCE_MS,
  createXmlSaveCoalescer,
  type XmlRestore,
} from "./xml-save-coalesce";

// Plan S15 — F9. bpmn-js fires commandStack.changed on every command: a move,
// a rename, a connection (bpmn-editor.tsx's handleChanged). Before this slice
// each one ran a PUT and a gap analysis, so one drag was one write and one
// audit row. The coalescer below is the pure half, and it is what these tests
// drive. The halves a `tsx --test` run cannot reach — that the editor no longer
// remounts, and that the 409 banner appears on screen — are pinned here as
// source-text assertions and walked in the review record.

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

function src(rel: string): string {
  const text = readFileSync(join(root, rel), "utf8");
  assert.ok(text.length > 2000, `${rel} read only ${text.length} chars`);
  return text;
}

/** A clock the test drives, so no assertion here waits on real time. */
function fakeClock(): {
  setTimer: (fn: () => void, ms: number) => number;
  clearTimer: (handle: unknown) => void;
  advance: (ms: number) => void;
  readonly armed: number;
} {
  let now = 0;
  let seq = 0;
  const timers = new Map<number, { at: number; fn: () => void }>();
  return {
    setTimer(fn: () => void, ms: number): number {
      seq += 1;
      timers.set(seq, { at: now + ms, fn });
      return seq;
    },
    clearTimer(handle: unknown): void {
      timers.delete(handle as number);
    },
    advance(ms: number): void {
      now += ms;
      for (const [id, timer] of [...timers]) {
        if (timer.at <= now) {
          timers.delete(id);
          timer.fn();
        }
      }
    },
    get armed(): number {
      return timers.size;
    },
  };
}

interface Recorder {
  readonly started: string[];
  readonly concurrentPeak: number;
  resolve: (index: number) => Promise<void>;
  reject: (index: number, error: unknown) => Promise<void>;
  save: (xml: string) => Promise<void>;
}

function recorder(): Recorder {
  const started: string[] = [];
  const settle: Array<{ ok: () => void; fail: (error: unknown) => void }> = [];
  let live = 0;
  let peak = 0;

  return {
    started,
    get concurrentPeak(): number {
      return peak;
    },
    save(xml: string): Promise<void> {
      started.push(xml);
      live += 1;
      peak = Math.max(peak, live);
      return new Promise<void>((ok, fail) => {
        settle.push({
          ok: () => {
            live -= 1;
            ok();
          },
          fail: (error: unknown) => {
            live -= 1;
            fail(error);
          },
        });
      });
    },
    async resolve(index: number): Promise<void> {
      settle[index].ok();
      await new Promise((done) => setTimeout(done, 0));
    },
    async reject(index: number, error: unknown): Promise<void> {
      settle[index].fail(error);
      await new Promise((done) => setTimeout(done, 0));
    },
  };
}

test("the debounce window is the one the plan names", () => {
  assert.equal(XML_SAVE_DEBOUNCE_MS, 750);
});

test("commands inside the window produce one write carrying the last payload", () => {
  const clock = fakeClock();
  const writes = recorder();
  const coalescer = createXmlSaveCoalescer({
    save: writes.save,
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>one</xml>");
  clock.advance(300);
  coalescer.submit("<xml>two</xml>");
  clock.advance(300);
  coalescer.submit("<xml>three</xml>");
  assert.deepEqual(writes.started, [], "a write ran before the window closed");

  clock.advance(XML_SAVE_DEBOUNCE_MS);
  assert.deepEqual(
    writes.started,
    ["<xml>three</xml>"],
    "three commands did not coalesce into one write of the last payload",
  );
});

test("a command after the window produces a second write", async () => {
  const clock = fakeClock();
  const writes = recorder();
  const coalescer = createXmlSaveCoalescer({
    save: writes.save,
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>first</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  await writes.resolve(0);

  coalescer.submit("<xml>second</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);

  assert.deepEqual(writes.started, ["<xml>first</xml>", "<xml>second</xml>"]);
});

test("a second command during an in-flight save does not produce two writes", async () => {
  const clock = fakeClock();
  const writes = recorder();
  const coalescer = createXmlSaveCoalescer({
    save: writes.save,
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>a</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  assert.deepEqual(writes.started, ["<xml>a</xml>"]);
  assert.equal(coalescer.inFlight, true);

  // The second command's own window closes while the first write is still out.
  coalescer.submit("<xml>b</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  assert.deepEqual(
    writes.started,
    ["<xml>a</xml>"],
    "the in-flight guard let a second write start beside the first",
  );

  await writes.resolve(0);
  assert.deepEqual(
    writes.started,
    ["<xml>a</xml>", "<xml>b</xml>"],
    "the queued command was dropped instead of written after the first settled",
  );
  assert.equal(
    writes.concurrentPeak,
    1,
    "two writes were in flight at the same time",
  );
});

test("a failed save hands back the last acknowledged xml, not the last keystroke", async () => {
  const clock = fakeClock();
  const writes = recorder();
  const restores: XmlRestore[] = [];
  const coalescer = createXmlSaveCoalescer({
    save: writes.save,
    onFailed: (_error, restore) => restores.push(restore),
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>acked</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  await writes.resolve(0);

  coalescer.submit("<xml>doomed</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  await writes.reject(1, new Error("boom"));

  assert.deepEqual(restores, [{ kind: "restore", xml: "<xml>acked</xml>" }]);
});

test("a failed save keeps a newer command instead of restoring over it", async () => {
  const clock = fakeClock();
  const writes = recorder();
  const restores: XmlRestore[] = [];
  const coalescer = createXmlSaveCoalescer({
    save: writes.save,
    onFailed: (_error, restore) => restores.push(restore),
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>acked</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  await writes.resolve(0);

  coalescer.submit("<xml>doomed</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  // The consultant keeps editing while that write is out, and its window
  // closes before the failure lands.
  coalescer.submit("<xml>newer</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  await writes.reject(1, new Error("boom"));

  assert.deepEqual(restores, [
    { kind: "keep", reason: "newer-command-queued" },
  ]);
  assert.deepEqual(writes.started, ["<xml>acked</xml>", "<xml>doomed</xml>", "<xml>newer</xml>"]);
});

test("a first save that fails with nothing acknowledged says so", async () => {
  const clock = fakeClock();
  const writes = recorder();
  const restores: XmlRestore[] = [];
  const coalescer = createXmlSaveCoalescer({
    save: writes.save,
    onFailed: (_error, restore) => restores.push(restore),
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>only</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  await writes.reject(0, new Error("boom"));

  assert.deepEqual(restores, [
    { kind: "keep", reason: "no-acknowledged-xml" },
  ]);
});

test("cancel drops a command whose window has not closed", () => {
  const clock = fakeClock();
  const writes = recorder();
  const coalescer = createXmlSaveCoalescer({
    save: writes.save,
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>abandoned</xml>");
  coalescer.cancel();
  clock.advance(XML_SAVE_DEBOUNCE_MS * 4);

  assert.deepEqual(writes.started, []);
  assert.equal(clock.armed, 0, "cancel left a timer armed");
});

test("the acknowledged xml is the server's answer, which the precondition then quotes", async () => {
  const clock = fakeClock();
  const saved: string[] = [];
  const coalescer = createXmlSaveCoalescer({
    save: async (xml: string) => {
      saved.push(xml);
    },
    onSaved: (xml: string) => saved.push(`ack:${xml}`),
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });

  coalescer.submit("<xml>x</xml>");
  clock.advance(XML_SAVE_DEBOUNCE_MS);
  await new Promise((done) => setTimeout(done, 0));

  assert.deepEqual(saved, ["<xml>x</xml>", "ack:<xml>x</xml>"]);
});

test("the editor imports once per mount and no longer remounts on every command", () => {
  const editor = src("components/bpmn/bpmn-editor.tsx");

  assert.match(
    editor,
    /\}, \[readOnly\]\);/,
    "the modeler effect still depends on xml, so every command destroys it",
  );
  assert.doesNotMatch(
    editor,
    /\[readOnly, xml\]/,
    "the modeler effect still lists xml beside readOnly",
  );
  assert.match(
    editor,
    /importXml: \(nextXml: string\) => Promise<void>;/,
    "BpmnEditorHandle does not expose an imperative import",
  );
  assert.match(
    editor,
    /void modeler\.importXML\(xmlRef\.current\)/,
    "the mount import no longer reads the xml held in a ref",
  );
});

test("the workspace coalesces its saves and drives the editor imperatively", () => {
  const workspace = src("components/process/process-workspace.tsx");

  assert.match(
    workspace,
    /createXmlSaveCoalescer/,
    "handleXmlChange still writes on every command",
  );
  assert.doesNotMatch(
    workspace,
    /const handleXmlChange = async \(xml: string\): Promise<void> => \{\n    if \(!canEditAll\) \{\n      return;\n    \}\n\n    const previousXml = processState\?\.bpmnXml;/,
    "the un-debounced handleXmlChange body is still there",
  );
  assert.match(
    workspace,
    /editorRef\.current\?\.importXml\(/,
    "an external xml change no longer reaches the editor through the handle",
  );
  // The in-flight window covers the WRITE only. runGapAnalysis is a read, and
  // awaiting it inside the window wedges the queue for good: analyzeDebounced
  // drops a superseded promise without settling it.
  assert.match(
    workspace,
    /const writeXml = useCallback\([\s\S]*?void runGapAnalysis\(\);[\s\S]*?\[engagementId, streamType, runGapAnalysis\],/,
    "writeXml does not end by kicking the gap analysis off unawaited",
  );
  assert.doesNotMatch(
    workspace,
    /const writeXml = useCallback\([\s\S]*?await runGapAnalysis\(\);/,
    "the gap analysis is awaited inside the in-flight window",
  );
});

test("a stale write is refused on screen, not silently overwritten", () => {
  const workspace = src("components/process/process-workspace.tsx");
  const service = src("lib/services/process-service.ts");
  const types = src("lib/types/index.ts");

  assert.match(
    types,
    /updatedAt\?: string;/,
    "ProcessState carries no updatedAt for the client to quote back",
  );
  assert.match(
    service,
    /expectedUpdatedAt/,
    "saveXml sends no precondition",
  );
  assert.match(
    workspace,
    /status === 409/,
    "the workspace does not recognise a refused stale write",
  );
  assert.match(
    workspace,
    /actionLabel: "Reload the diagram"/,
    "the conflict banner offers no way back",
  );
  // And the reload clears the conflict it came from: a banner still saying
  // "Reload before saving" after the reload is `ambiguous-signals`.
  assert.match(
    workspace,
    /actionLabel: "Reload the diagram",[\s\S]*?setBanner\(null\);[\s\S]*?void load\(\);/,
    "the reload leaves the conflict banner it came from on screen",
  );
});
