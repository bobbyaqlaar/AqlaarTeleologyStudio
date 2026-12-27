---
status: active
scope:
  - services/api/db.py
  - apps/web/lib/mock/store.ts
  - apps/web/lib/mock/process-store.ts
  - apps/web/lib/mock/teleology-store.ts
  - apps/web/components/engagements/create-engagement-dialog.tsx
  - README.md
  - docs/SPECS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/PRODUCT_BACKLOG.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# The sample client is Zenith Tech

## Problem

Owner's request, 2026-12-27: update "Acme corp" to "Zenith Tech" across, as the
sample. The sample engagement is written in two places that mirror each other,
the API seed (`services/api/db.py`) and the web mock stores, and is quoted by the
client-name placeholder and the current docs. No test reads it.

## Approach

1. **Name and id change together.** `Acme Corp` becomes `Zenith Tech`,
   `eng-acme-001` becomes `eng-zenith-001`, and the rows derived from it
   (`stream-*-acme`, `tel-o2c-*-acme-001`) follow. An id that kept the old name
   would show it in every URL and every `curl` in the manual.
2. **No migration.** The seed fills an empty database only and rewrites nothing,
   which the README already says. A database that holds the Acme sample keeps it.
   The one effect there: `_seed_workshop_rows` looks for the new id, so it adds
   no sample comment to a database seeded before that table existed.
3. **Not renamed.** Dated plans, archive rows, reviews and backlog evidence,
   which say what was true then. Tests whose own client is called "Acme".
   `DEFAULT_INSTANCE_URLS` in `connectors_router.py`: those are hostnames the
   API calls on connect, and a "zenithtech" one could be a real company's.

`docs/DemoScript.md` is gitignored; the same change is made in the local copy.

## Pillars

- P1 applies — scope above; written before the edit.
- P2 applies — a rename in place; no new code and no package.
- P3 n/a — no new execution path.
- P4 applies — the seed is run on an empty database and its rows read; the API and web suites run.
- P7 applies — TypeScript and Python literals only; `tsc`, lint and ruff run.
- P8 n/a — emits no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — calls no model.
- P11 n/a — reads no external content.
- P12 n/a — touches no credential.
- P13 n/a — changes no gate or threshold.
- P14 applies — the knowledge graph fixture is rebuilt; no other baseline holds the name.
- P15 n/a — adds no signal.
- P16 n/a — no fallback or repair step; existing databases are covered in Approach 2.

## Deviations

none

## Dependencies

none

## Levers

- `grep-for-siblings` — every tracked use of the name was listed and is either renamed or named under "Not renamed".
- `docs-match-behaviour` — the ids in the manuals are the ids the seed writes.
- `fixture-truth` — the web mock and the API seed keep the same id and client.
