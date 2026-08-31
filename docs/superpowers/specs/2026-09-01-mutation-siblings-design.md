# Mutation siblings — Design Spec

**Date:** 2026-09-01  
**Status:** Draft for review (design A approved in chat; this file is the written lock)  
**Follows:** `docs/superpowers/specs/2026-08-31-honest-writes-and-picker-design.md`  
**Does not start:** PB-001. Does not flip default `OTS_AUTH_MODE`. Does not start listTasks fixture or Fuseki empty-on-error.

---

## Goal

Failed writes that honest-writes already made throw must not look saved, loaded, or still-busy-with-no-error. Leftover silent mutation handlers get a visible error. Comment post failure is a write error, not Couldn't load comments. Failed BPMN save does not leave the canvas looking saved.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Approach | **A — local try/catch + existing banners.** No shared `runPersist`. No Sign in / Couldn't load card on a button press. |
| Error UI | Reuse the surface’s existing muted status line (`statusMessage`, `saveMessage`, or equivalent). Copy: keep “Couldn't load…”, “Sign in required”, “No comments yet”, “No engagements yet”. Write failures may use “Could not save.” / the thrown `Error.message`. |
| Comment post | On throw: **do not** `setLoadError(true)`. Keep the loaded thread. Set a write error string. Do not append the comment. |
| BPMN `handleXmlChange` | Capture XML before the optimistic update. On throw: restore that XML and set `saveMessage`. Do not leave the editor showing unsaved XML as if persist succeeded. |
| Busy flags | `finally` (or equivalent) always clears `busy` / `busyId` / `savingId` / `submitting`. |
| Sibling grep | After the listed files, grep remaining `await` mutations in `apps/web/components/{review,process,connectors,comments}`. Any still-uncaught write in those trees is in this slice. Do not expand to ontology extras or Fuseki. |
| Look | Do not restyle tokens or named-state cards. |

---

## Problem (current)

Services throw. These callers still do not catch, or they mislabel the failure:

| Caller | Today on throw |
|--------|----------------|
| `review-workspace` approve / reject / resolve / submit | Unhandled; `busyId` can stick; no error line. Does **not** set the success status (better than fake approve). |
| `process-workspace` apply/dismiss suggestion, setSystems, setFunctionUnit | Unhandled; canvas unchanged but no error. |
| `process-workspace` `handleXmlChange` | `saveMessage` set, but optimistic `bpmnXml` stays — looks saved. |
| `comment-thread` `handleSubmit` | `setLoadError(true)` → **Couldn't load comments** while the list was already loaded. |
| `connectors-workspace` disconnect / updateMapping | Unhandled; connect/preview already catch. |

Workshop and teleology writes already catch. Leave them unless the sibling grep finds a hole.

---

## UI

Pattern (match teleology / connect):

```ts
setBusy(true);
setStatusMessage(null);
try {
  await mutation();
  setStatusMessage("…succeeded.");
} catch (error: unknown) {
  setStatusMessage(
    error instanceof Error ? error.message : "Could not save.",
  );
} finally {
  setBusy(false);
}
```

Do not apply the success state update (queue refresh, comment append, connection row, process state from API) when the await throws.

`handleXmlChange` specifically:

1. Remember `previousXml` from current process state.
2. Optimistic `setProcessState` for editor typing (keep).
3. `saveXml` throws → restore `previousXml`, set `saveMessage`, do not run gap analysis.

---

## Tests

Source locks in `apps/web/lib/nested-honesty.test.ts` (or a small sibling file):

- `review-workspace.tsx`: `handleApprove` (and reject/resolve/submit) contain `catch`.
- `process-workspace.tsx`: `handleSetSystems` / `handleAssignFunction` / `handleAcceptSuggestion` contain `catch`; `handleXmlChange` restores prior XML (assert a restore/`previousXml`/`bpmnXml:` rollback appears next to the catch).
- `comment-thread.tsx`: `handleSubmit` catch must **not** call `setLoadError(true)`.
- `connectors-workspace.tsx`: `handleDisconnect` and `handleMappingUpdate` contain `catch`.

`cd apps/web && npm test` stays the unit gate. No new load kinds. Do not edit `workspace-load.ts`.

---

## Out of scope

- `processService.listTasks` local fixture.
- `fuseki_safe.fetch_graph_or_empty`.
- Live Jira/Salesforce (PB-001).
- Flipping default `OTS_AUTH_MODE`.
- Token / named-state look.
- Shared persist helper (approach B).
- Named-state cards on write failure (approach C).
- Deleting `tolerateNonAuth`.

---

## Approve when

1. Review approve while API down: error line; not “approved.”; control usable again.
2. Tag a process step while API down: error line; previous tag remains.
3. Edit BPMN while API down: error line; diagram XML matches last successful save, not the failed edit.
4. Post a comment while API down: thread still visible; not Couldn't load comments; comment not appended.
5. Disconnect a connector while API down: error line; still shows connected.

---

## Self-review

- No TBD. Approach A only. Comment post vs loadError is explicit.
- BPMN restore is explicit so “error string + looks saved” cannot both stand.
- Sibling grep is bounded to four component trees so the slice cannot wander into Fuseki.
- Does not flip auth or start PB-001.
