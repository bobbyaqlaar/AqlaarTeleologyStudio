# Honest writes and concept picker — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (this session). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remaining service writes and extras throw on a failed HTTP response. Concept picker shows nested Sign in / Couldn't load. The UI must not look saved, loaded, or empty-successful when the request failed.

**Architecture:** Strip `withApiFallback` from leftover `lib/services/*` methods and `engagementConfigService.update`. Review extras call `solutionsService` without wrapping `[]`. Production components stop calling `tolerateNonAuth`. Picker composes `AuthRequiredState` and `LoadFailedState`. Write callers catch and set a visible error; they do not apply mock or optimistic success.

**Tech Stack:** Next.js App Router, `tsx --test`, existing `assertThrows503` in `primary-read-5xx.test.ts`, existing named-state cards.

## Global Constraints

1. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
2. Keep copy: "Couldn't load…", "Sign in required", "No comments yet", "No engagements yet".
3. Do not restyle tokens or named-state look.
4. Do not add new load kinds. Keep `tolerateNonAuth` in `workspace-load.ts` (tests stay).
5. Spec: `docs/superpowers/specs/2026-08-31-honest-writes-and-picker-design.md`

---

## Files

- Modify: `apps/web/lib/services/primary-read-5xx.test.ts` — 5xx throws for create/delete/loadBaseline/saveXml/comment.add/updateRow/config.update
- Modify: `apps/web/lib/nested-honesty.test.ts` — picker AuthRequiredState + LoadFailedState; no production `tolerateNonAuth(` under components
- Modify: `apps/web/lib/services/engagement-service.ts`
- Modify: `apps/web/lib/services/stream-service.ts`
- Modify: `apps/web/lib/services/process-service.ts`
- Modify: `apps/web/lib/services/teleology-service.ts`
- Modify: `apps/web/lib/services/review-service.ts`
- Modify: `apps/web/lib/api/engagement-config-service.ts`
- Modify: `apps/web/components/process-model/concept-picker.tsx`
- Modify: `apps/web/components/streams/stream-grid.tsx`
- Modify: `apps/web/components/engagements/create-engagement-dialog.tsx`
- Modify: `apps/web/components/comments/comment-thread.tsx`
- Modify: `apps/web/components/process/process-workspace.tsx`
- Modify: `apps/web/components/workshop/workshop-workspace.tsx`
- Modify: `apps/web/components/process-model/process-model-workspace.tsx`
- Modify: `apps/web/components/ontology/ontology-workspace.tsx`
- Modify: `apps/web/components/reality/reality-workspace.tsx` if add has empty catch
- Docs: `docs/SPECS.md` service boundary; spec Status → Implemented

---

### Task 1: Failing 5xx write tests

- [ ] Extend `assertThrows503` coverage:

```ts
test("engagement create throws on 5xx instead of returning a sample engagement", async () => {
  await assertThrows503(() =>
    engagementService.create({ name: "X", client: "Y" }),
  );
});
test("engagement delete throws on 5xx", async () => {
  await assertThrows503(() => engagementService.delete("eng-1"));
});
test("stream loadBaseline throws on 5xx instead of marking the stream loaded", async () => {
  await assertThrows503(() => streamService.loadBaseline("eng-1", "p2p"));
});
test("process saveXml throws on 5xx instead of returning sample process state", async () => {
  await assertThrows503(() => processService.saveXml("eng-1", "o2c", "<xml/>"));
});
test("comment add throws on 5xx instead of returning a sample comment", async () => {
  await assertThrows503(() =>
    commentService.add({
      engagementId: "eng-1",
      streamType: "o2c",
      authorId: "u1",
      authorName: "A",
      role: "consultant",
      targetType: "bpmn_element",
      targetId: "t1",
      targetLabel: "Step",
      body: "hi",
      resolved: false,
    }),
  );
});
test("teleology updateRow throws on 5xx instead of returning a sample row", async () => {
  await assertThrows503(() =>
    teleologyService.updateRow("eng-1", "row-1", { goal: "g" }),
  );
});
test("engagement config update throws on 5xx instead of returning sample config", async () => {
  await assertThrows503(() =>
    engagementConfigService.update("eng-1", { functionUnits: [] }),
  );
});
```

Import `streamService` and `engagementConfigService`. Match `ProcessComment` / `UpdateTeleologyRowInput` / `UpdateEngagementConfigInput` fields from `lib/types`.

- [ ] Run `cd apps/web && npx tsx --test lib/services/primary-read-5xx.test.ts` — new tests FAIL (no throw).
- [ ] Strip `withApiFallback` on those methods (bare `apiFetch`; process `saveXml` still `saveProcessState` only after success).
- [ ] Re-run — PASS.

---

### Task 2: Picker + no production tolerateNonAuth

- [ ] In `nested-honesty.test.ts`:

```ts
test("concept picker 401 is AuthRequiredState; 5xx is LoadFailedState", () => {
  const body = src("components/process-model/concept-picker.tsx");
  assert.match(body, /AuthRequiredState/);
  assert.match(body, /LoadFailedState/);
  assert.match(body, /Couldn't load/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("production components do not call tolerateNonAuth", () => {
  const files = [
    "components/engagements/create-engagement-dialog.tsx",
    "components/workshop/workshop-workspace.tsx",
    "components/process-model/process-model-workspace.tsx",
    "components/process/process-workspace.tsx",
    "components/ontology/ontology-workspace.tsx",
  ];
  for (const file of files) {
    assert.doesNotMatch(src(file), /tolerateNonAuth\(/);
  }
});
```

- [ ] Picker: `loadKind` or `authRequired` + `loadError`; nested cards; retry calls `search(query)` if `query.trim().length >= 2`.
- [ ] Replace `tolerateNonAuth(...)` with the inner `apiFetch` call so parent `runWorkspaceLoad` sees the throw. Create dialog: `try { await ontologyService.listBaselines() } catch` → nested named state; keep default `INDUSTRIES` as the local catalog, not as a fake API body.
- [ ] Stream grid: `catch` → `setLoadError` string; do not `setStreams`.
- [ ] Create submit, comment add, process `handleSave` / `handleXmlChange`: `catch` → visible error; do not append comment / do not set “saved”.
- [ ] Workshop mutation `catch {}`: set a visible error string (parking/step comment stays unsent).

---

### Task 3: Docs + full unit gate

- [ ] SPECS service boundary: leftover writes throw; picker named states.
- [ ] Spec Status: Implemented.
- [ ] `cd apps/web && npm test` — fail 0.

---
