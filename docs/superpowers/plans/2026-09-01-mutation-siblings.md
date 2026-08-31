# Mutation siblings — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Leftover mutation handlers show a visible error, clear busy flags, and do not look saved or like a failed load when the write throws.

**Architecture:** Approach A only — local try/catch and existing muted banners. No shared `runPersist`. No named-state card on a button. Comment post uses `saveError`, not `loadError`. BPMN `handleXmlChange` restores `previousXml` on throw.

**Tech Stack:** Next.js App Router, `tsx --test`, source locks in `apps/web/lib/nested-honesty.test.ts`.

## Global Constraints

1. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
2. Keep copy: "Couldn't load…", "Sign in required", "No comments yet", "No engagements yet". Write failures may use "Could not save." or `Error.message`.
3. Do not restyle tokens or named-state look.
4. Do not add new load kinds. Do not edit `workspace-load.ts`. Do not delete `tolerateNonAuth`.
5. Do not start `listTasks` fixture or `fuseki_safe` empty-on-error.
6. Spec: `docs/superpowers/specs/2026-09-01-mutation-siblings-design.md`

---

## Files

- Modify: `apps/web/lib/nested-honesty.test.ts`
- Modify: `apps/web/components/comments/comment-thread.tsx`
- Modify: `apps/web/components/review/review-workspace.tsx`
- Modify: `apps/web/components/process/process-workspace.tsx`
- Modify: `apps/web/components/connectors/connectors-workspace.tsx`
- Docs: spec Status → Implemented

---

### Task 1: Failing source locks

**Files:**
- Modify: `apps/web/lib/nested-honesty.test.ts`

**Interfaces:**
- Consumes: existing `src()` helper in that file
- Produces: tests that fail until Task 2 lands

- [ ] **Step 1: Add this helper and tests after the existing `src` function**

```ts
function fnBody(source: string, name: string): string {
  const start = source.indexOf(`const ${name}`);
  assert.ok(start >= 0, `missing ${name}`);
  const next = source.indexOf("\n  const ", start + 1);
  const end = next >= 0 ? next : source.length;
  return source.slice(start, end);
}
```

```ts
test("review mutations catch and do not claim success without await completing", () => {
  const body = src("components/review/review-workspace.tsx");
  for (const name of [
    "handleApprove",
    "handleReject",
    "handleResolve",
    "handleSubmitStream",
  ]) {
    const fn = fnBody(body, name);
    assert.match(fn, /catch/);
    assert.match(fn, /finally/);
  }
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("process mutations catch; xml change restores previousXml", () => {
  const body = src("components/process/process-workspace.tsx");
  for (const name of [
    "handleAcceptSuggestion",
    "handleDismissSuggestion",
    "handleSetSystems",
    "handleAssignFunction",
  ]) {
    assert.match(fnBody(body, name), /catch/);
  }
  const xml = fnBody(body, "handleXmlChange");
  assert.match(xml, /previousXml/);
  assert.match(xml, /catch/);
  assert.match(xml, /bpmnXml: previousXml/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("comment submit catch does not setLoadError true", () => {
  const body = src("components/comments/comment-thread.tsx");
  const submit = fnBody(body, "handleSubmit");
  assert.match(submit, /catch/);
  assert.doesNotMatch(submit, /setLoadError\(true\)/);
  assert.match(body, /saveError/);
  assert.match(body, /Could not save/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("connector disconnect and mapping update catch", () => {
  const body = src("components/connectors/connectors-workspace.tsx");
  assert.match(fnBody(body, "handleDisconnect"), /catch/);
  assert.match(fnBody(body, "handleMappingUpdate"), /catch/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});
```

- [ ] **Step 2: Run tests — expect FAIL**

Run: `cd apps/web && npx tsx --test lib/nested-honesty.test.ts`

Expected: new tests FAIL (`missing handleApprove` catch / no `previousXml` / `setLoadError(true)` still present).

- [ ] **Step 3: Do not implement UI yet.** If any new test already PASSES, the lock is too weak — tighten it before Task 2.

---

### Task 2: Wire catch + banners

**Files:**
- Modify: `apps/web/components/comments/comment-thread.tsx`
- Modify: `apps/web/components/review/review-workspace.tsx`
- Modify: `apps/web/components/process/process-workspace.tsx`
- Modify: `apps/web/components/connectors/connectors-workspace.tsx`

**Interfaces:**
- Consumes: services already throw (`reviewService.approve`, `processService.saveXml`, `commentService.add`, `connectorService.disconnect`, …)
- Produces: visible error strings; busy flags cleared; no success state on throw

- [ ] **Step 1: Comment thread**

Add `const [saveError, setSaveError] = useState<string | null>(null);`

Clear it when starting a successful-path submit. In `handleSubmit`:

```ts
    setSubmitting(true);
    setSaveError(null);
    try {
      const comment = await commentService.add({
        /* existing fields unchanged */
      });
      setComments((current) => [...current, comment]);
      setBody("");
    } catch (error: unknown) {
      setSaveError(
        error instanceof Error ? error.message : "Could not save.",
      );
    } finally {
      setSubmitting(false);
    }
```

Do **not** call `setLoadError(true)` in this catch. Keep `setLoadError(false)` off the success path unless a load retry needs it — do not use loadError for post failure.

In the composer block (still only when `view !== "auth" && view !== "error"`), after the textarea:

```tsx
          {saveError ? (
            <p className="text-sm text-muted-foreground">{saveError}</p>
          ) : null}
```

- [ ] **Step 2: Review handlers**

Wrap each of `handleApprove`, `handleReject`, `handleResolve`, `handleSubmitStream` like:

```ts
  const handleApprove = async (item: ReviewQueueItem): Promise<void> => {
    setBusyId(item.id);
    setStatusMessage(null);
    try {
      refreshQueue(await reviewService.approve(engagementId, item.id));
      setStatusMessage(`${item.title} approved.`);
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    } finally {
      setBusyId(null);
    }
  };
```

Same shape for reject / resolve / submitStream (keep their existing success messages). `handleResubmit` that only delegates to `handleSubmitStream` needs no extra catch.

- [ ] **Step 3: Process mutations**

Each of `handleAcceptSuggestion`, `handleDismissSuggestion`, `handleSetSystems`, `handleAssignFunction`:

```ts
    try {
      const next = await processService.setSystems(
        engagementId,
        streamType,
        selectedId,
        systems,
      );
      setProcessState(next);
      await refreshTasks();
    } catch (error: unknown) {
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
```

Keep `await runGapAnalysis()` only on the success path of accept/assign (inside the try, after `setProcessState`). Do not call it after a throw.

`handleXmlChange`:

```ts
  const handleXmlChange = async (xml: string): Promise<void> => {
    if (!canEditAll) {
      return;
    }
    const previousXml = processState?.bpmnXml;
    setStructureProposals([]);
    setProcessState((current) =>
      current ? { ...current, bpmnXml: xml } : current,
    );
    try {
      await processService.saveXml(engagementId, streamType, xml);
      await runGapAnalysis();
    } catch (error: unknown) {
      if (previousXml !== undefined) {
        setProcessState((current) =>
          current ? { ...current, bpmnXml: previousXml } : current,
        );
      }
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save process map.",
      );
    }
  };
```

The identifier `previousXml` and the property update `bpmnXml: previousXml` must appear so Task 1 tests pass.

- [ ] **Step 4: Connector disconnect + mapping**

`handleDisconnect` — match connect: try/catch, `setBusy(false)` in `finally` (today `setBusy(false)` is after await and is skipped on throw):

```ts
  const handleDisconnect = async (
    connectorType: ConnectorType,
  ): Promise<void> => {
    setBusy(true);
    setStatusMessage(null);
    try {
      const updated = await connectorService.disconnect(
        engagementId,
        connectorType,
      );
      if (updated) {
        setConnections((current) =>
          current.map((item) =>
            item.connectorType === connectorType ? updated : item,
          ),
        );
        setPreview(null);
        setStatusMessage(
          `${CONNECTOR_FIXTURE_MAP[connectorType].label} disconnected.`,
        );
      }
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    } finally {
      setBusy(false);
    }
  };
```

`handleMappingUpdate`: try/catch, `setSavingId(null)` in `finally`, on throw `setStatusMessage` (connectors already have `statusMessage`). Do not update `mappings` on throw.

- [ ] **Step 5: Re-run Task 1 tests — expect PASS**

Run: `cd apps/web && npx tsx --test lib/nested-honesty.test.ts`

Expected: fail 0.

- [ ] **Step 6: Sibling grep (bounded)**

Run from repo root:

```bash
rg -n "await (reviewService|processService|commentService|connectorService)\\." \
  apps/web/components/review \
  apps/web/components/process \
  apps/web/components/connectors \
  apps/web/components/comments
```

Every mutation `await` in those four trees must sit inside a `try` that has `catch`. Load-path `await` inside `runWorkspaceLoad` / `readLoadResult` is fine. If a write is still uncaught, wrap it with the same banner pattern before continuing.

Do not grep ontology / Fuseki / `listTasks`.

---

### Task 3: Docs + unit gate

**Files:**
- Modify: `docs/superpowers/specs/2026-09-01-mutation-siblings-design.md` — Status: Implemented
- Modify: this plan — checkboxes to `[x]` when done

- [ ] **Step 1:** Set spec Status to `Implemented`.
- [ ] **Step 2:** Run `cd apps/web && npm test` — expected: fail 0.
- [ ] **Step 3:** Commit on the feature branch (not `main` unless the executor was told to work on main):

```bash
git add apps/web/lib/nested-honesty.test.ts \
  apps/web/components/comments/comment-thread.tsx \
  apps/web/components/review/review-workspace.tsx \
  apps/web/components/process/process-workspace.tsx \
  apps/web/components/connectors/connectors-workspace.tsx \
  docs/superpowers/specs/2026-09-01-mutation-siblings-design.md \
  docs/superpowers/plans/2026-09-01-mutation-siblings.md
git commit -m "$(cat <<'EOF'
feat(ui): surface errors on leftover mutation siblings

Failed review, process, connector, and comment posts show an error and do not look saved or like a load failure.
EOF
)"
```

Never `git add .superpowers/`. Do not push unless asked. Do not start PB-001.

---

## Spec coverage (self-review)

| Spec | Task |
|------|------|
| Approach A, banners, no new cards | Task 2 |
| Comment post ≠ loadError | Task 1 test + Task 2 step 1 |
| BPMN restore previousXml | Task 1 test + Task 2 step 3 |
| Busy finally | Task 1 review `finally` + Task 2 steps 2/4 |
| Sibling grep four trees | Task 2 step 6 |
| Out of scope listTasks / Fuseki / PB-001 / tokens | Global constraints |
| Approve-when 1–5 | Manual after merge; unit gate is npm test |
