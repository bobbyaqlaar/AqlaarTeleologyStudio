---
status: active
scope:
  - apps/web/app/engagements/**
  - apps/web/components/**
  - apps/web/lib/**
  - apps/web/ci-baseline.json
  - .github/workflows/ci-web.yml
  - services/api/tests/test_ci_workflow_refs.py
  - docs/**
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-113 — the type errors stop the production build

## Problem

Measured on `2c17ef7`, 2026-12-27: `cd apps/web && npx next build` exits **1**.
It compiles, then type-checks, and stops at the first of **37** errors
(`app/engagements/[id]/connectors/page.tsx:37`). The web app cannot be built for
production. CI never runs a build, and the ratchet accepts 37, so nothing said so.

The errors have a few causes:

1. **A closed type on an open value** (27). `ValueStream.type`, comments,
   objective rows and options carry a `string`, because Step 1 makes `custom-*`
   processes and functions and the API accepts them. Service functions and view
   models still declare the five-value `ValueStreamType`, or `FunctionalUnit`.
2. **Real defects** (3):
   - the Ask "systems" answers read `system.label`; a `SystemDef` has `name`, so
     each button is drawn with **no text**;
   - the connector preview passes a fourth argument that the function never had;
   - an Ask author may be `"admin"`, a role that does not exist
     (`"administrator"`).
3. **Tests and an unused mock** (7): a callback the compiler believes is never
   assigned, `registerHooks` missing from `@types/node` 20 while CI runs Node
   22, a fixture list typed too narrowly, a spread of an optional field.

## Approach

1. **Widen the declaration, never cast the value.** Where the value comes from
   data, the parameter or field becomes `string`. The closed types stay where a
   list really is closed: the standard catalogues, `Record` keys, `parseValueStreamId`.
2. **Where widening exposes a lookup in a closed `Record`**, use the accessors
   PB-117 made for it: `streamMetaFor` and `functionUnitMeta`. Those are places
   a custom process would have crashed or drawn nothing.
3. Fix the three defects at their source.
4. Type `registerHooks` inside the one test that uses it, rather than change a package. Its namespace is declared `export =`, so it cannot be augmented.
5. **`tsc_errors` goes 37 → 0**, and `ci-web.yml` gains a blocking
   `npm run build` step. `test_ci_workflow_refs.py` fails if that step goes, if
   it loses its gate tag, or if the Next config skips type checking.

Not here: the 14 lint errors. They do not stop a build, and stay PB-113's.

## Pillars

- P1 applies — this record, written before the edits; scope above.
- P2 applies — reuses `streamMetaFor` and `functionUnitMeta`; no package; one new test file; one unused mock function removed rather than typed.
- P3 n/a — no new execution path in the app; a CI step runs a build.
- P4 applies — red first: the build exits 1 and `tsc` reads 37. The systems buttons get a rendering test. The CI test is mutation-checked.
- P7 applies — no `any`, no `@ts-ignore`, no new cast on a data value.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — calls no model.
- P11 n/a — reads no new content.
- P12 n/a — no credential; the build needs none.
- P13 applies — the ratchet is lowered to 0, never raised; type checking is never skipped, and a test holds that.
- P14 applies — `ci-baseline.json` and the knowledge graph fixture move in this commit.
- P15 applies — "Compiled successfully" is printed by a build that then fails; the CI step is judged by exit code.
- P16 n/a — no fallback or repair step.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — the type said five streams, the API takes any.
- `failure-mode-visibility` — a build nobody runs cannot report that it fails.
- `one-catalog` — unknown ids go through the existing accessors.
