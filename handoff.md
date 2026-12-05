# Handoff — aqlaar-teleology-studio

**Date:** 2026-12-05
**Branch:** `main`
**HEAD:** `cc6f513` — `docs: the UI review and the workshop journey remediation plan`
**Remote:** local `main` is **44 commits ahead** of `origin/main` (`2a84204`). **Do not push unless asked.**

**Next slice: S4** — make `.github/workflows/ci-python-fastapi.yml` loadable again.
Read `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` § S4; the
design record that unlocks it is already committed.

This replaces the 2026-11-25 handoff wholesale. Three standing instructions in that
version are now **wrong** — see § Corrections before acting on anything you remember.

---

## What is now true

The work is driven by two documents produced on 2026-12-04 and committed on 2026-12-05:

| Document | What it is |
|---|---|
| `docs/UI_REVIEW_2026-12-04.md` | 18 findings (6 CRITICAL, 6 MAJOR, 6 MINOR), each with `file:line` evidence, a sweep of all 14 pillars, and a ranked backlog. Reviews whether a consultant can run the five-step Ontology & Teleology workshop live in an enterprise room |
| `docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md` | 16 slices, each with commands, expected output and a "done when". **S1, S2 and S3 have landed.** S4 is next |

The gate's record for S4–S15 is `.agent-rfc/designs/workshop-journey-remediation.md`
(`status: active`, 16 scope globs), and its review record is
`.agent-rfc/reviews/workshop-journey-remediation.md` (**no passes yet** — S4 writes
`## Pass 1`). S16 and the deferred findings need **their own** design records; do not
build them under this one.

### Landed on this `main` since the last handoff

| Commit | What |
|---|---|
| `99cc2d7`…`f3ea3fa` | The nine evidence-store commits, replayed from `claude/beautiful-kapitsa-d578d8` by `git cherry-pick`. Closes PB-063 (workshop key theft), PB-076 (connector seed race), PB-084 (connector write gate), PB-064 (delete leaves no graph), and lands Evidence v1 with the Salesforce and Jira adapters |
| `e313128` | **S2** — rebuilt the committed knowledge graph: 679 → 580 nodes, dropping 44 `scripts/**` and 41 `runtime/**` nodes for paths `git ls-files` returns nothing for. Archived as PB-115 |
| `1ef143d` | **S1** — the design record and an opened review record |
| `e1ab2bf` | Fix to S1: the 14 pillar answers were written in a form the gate cannot parse (see § Corrections) |
| `cc6f513` | The two documents above |
| `dbc7002` | **S3** — `docs/review-levers.md` § Repo gates corrected (service dependencies, the eight real workflows, a Typecheck/Lint row); PB-108…PB-114 filed, which the landed design record already cited |
| `016640a` | The knowledge graph re-synced with S1's two records (580 → 582 nodes); `kg check` green |

**Do not re-archive and do not credit to a new slice:** PB-063, PB-064, PB-076,
PB-084 are closed and already in `docs/PRODUCT_ARCHIVE.md`.

---

## Corrections to the previous handoff

1. **"Do not commit a regenerated knowledge graph (T4)" — no longer the rule.**
   S2 rebuilt and committed it deliberately (`e313128`), because the committed graph
   still mapped `scripts/**` and `runtime/**`, which framework 3.0.0 de-vendored. The
   backlog's **T4** asks for exactly this ("Commit the knowledge graph and fail CI
   when it is stale"). `kg_mode` is still `off`, so this is hygiene, not a gate.
   **Re-run `bash .githooks/process-gate kg check` and commit the graph whenever a
   slice adds or removes a tracked file.** Note the trap: a *failing* check
   regenerates the file in place, so a bare diagnostic run dirties the tree.
2. **`README.md` is not staged.** It was committed in `99cc2d7`. There is nothing to
   ask the owner about.
3. **HEAD is not `f31e451`.** That commit is now 12 commits back.

---

## Working tree right now

```
 M .claude/launch.json                              # do NOT commit
?? .agent-rfc/designs/agentsmith-2-0-upgrade.md     # leave untracked — P1–P12 are literal "TODO"
?? handoff.md                                       # this file
```

- Do **not** commit `.claude/launch.json`.
- Do **not** commit `agentsmith-2-0-upgrade.md`. The gate lists it as an active design
  and refuses it (`P1 'TODO'`); it unlocks nothing and blocks nothing. **Owner-only.**
- Stash `pre-ff wizard tenant tree` is a backup, not the working tree.
- Do not amend any commit at or before `cc6f513`.

---

## The one thing that makes S4 first

`.github/workflows/ci-python-fastapi.yml:190` does
`uses: ./.github/workflows/eval-ttft-live.yml`, and **that file does not exist** —
`.github/workflows/` holds eight files and that is not one of them. GitHub rejects the
workflow whole, so ruff, `kg check`, the RFC gate and the API suite have **never run**
on this `main`. Until S4 lands, nothing downstream may be described as covered by CI,
including S2's now-green graph.

---

## Tests & environment

```bash
cd apps/web && npm test
```

```bash
uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
```

Authoritative, current list: `docs/review-levers.md` § **Repo gates** — corrected by S3
on 2026-12-05 and now naming the service dependencies and the CI gap.

- **The API suite needs services up:** `docker compose up -d postgres fuseki` —
  Postgres **5434**, Fuseki **3030**. With both up: **397 passed**. On a cold machine:
  `182 passed, 8 failed, 50 errors`, every failure a `psycopg.OperationalError …
  Connection refused`. That reading is *service down*, not *code broken* — do not file
  it as a defect.
- As of 2026-12-05 `ots-postgres-1` and `ots-fuseki-1` are **up** (28h).
  `ots-keycloak-1` is **stopped**, so Playwright's `sso-required` project cannot be run
  here: it fails closed without Keycloak on 8081
  (`apps/web/playwright.config.ts:11-13`). Playwright `baseURL` is `http://localhost:3100`.
- Bare `pytest` at the repository root collection-fails (no `psycopg`).
- Frontend baseline, measured at `cc6f513`: `npx tsc --noEmit` → **45 errors / 21
  files**; `npm run lint` → **543 errors, 8713 warnings**. **Both are red at HEAD.** Do
  not treat either as a gate until plan S5 lands the ratchet; the residue is **PB-113**.
- Web unit tests run `tsx --test lib/**/*.test.ts lib/*.test.ts` — component tests
  outside `lib/` are **not** run.
- Ruff pinned `0.15.20`. Alembic head `s130a3b4c5d6` (evidence schema `example_value`).
- Local AgentSmith **4.0.1**; CI installs `setup-agentsmith@v3.0.0`. Do not sync rule
  files to 4.0.1. Local `rules check` exits 1 against that mismatch.
- OTel: `http://localhost:6006/v1/traces`. Note: gate spans are **not** being exported —
  500 batches are spooled in `~/.agent-framework/state/gate-spans` and 18572 were
  dropped because no collector took them. Not an OTS defect.
- Do not print secrets. Do not reload `AUTH_MODE` mid-suite.
- If `localhost:3100` / `8000` do not answer, say the pages were **not** clicked. Do not
  describe a browser walk that did not happen.

---

## How to land a slice

Naming a slice means the whole slice.

1. **Design** — the gate's record for S4–S15 already exists. For S16 or anything
   deferred, `agentsmith design new <slug> --scope <glob>` first. Answer **every**
   pillar, in the form the gate parses: `- P<n> applies|n/a|gap — <why>`, nothing
   before the `P`. A `gap` names a backlog id that **exists**.
2. **Tests that can fail**, then the implementation.
3. **Review** — add `## Pass N — findings: K` to
   `.agent-rfc/reviews/workshop-journey-remediation.md` in the **same commit** as the
   code, until a pass finds 0, then the Groups 1–7 sign-off. Per that record's standing
   obligation, `keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
   `matches-the-existing-component-language` must be **declared** unverifiable with what
   was looked at by eye — never `[x] checked` by implication. Each pass names which
   `apps/web/node_modules/next/dist/docs/` guide it read (**next@16.2.9**), per
   `apps/web/AGENTS.md`.
4. **Backlog** — archive the row in `docs/PRODUCT_ARCHIVE.md` with date and evidence;
   dated close sentence in `docs/PRODUCT_BACKLOG.md`; remove the open row.
5. **Knowledge graph** — `bash .githooks/process-gate kg check`; commit
   `.agent-rfc/fixtures/knowledge_graph.json` in the same commit if it moved.
6. **Commit** — conventional subject ≤ 72 chars, with trailers:

```
Design: .agent-rfc/designs/workshop-journey-remediation.md
Review: .agent-rfc/reviews/workshop-journey-remediation.md
```

**One commit per slice.** A commit carries exactly **one** `Design:` trailer
(`~/.agent-framework/scripts/process_gate.py:417` — `trailer()` returns a single
value), so a commit spanning two designs is refused path by path, and **a merge commit
cannot satisfy this gate at all**. That is why the evidence-store branch had to be
cherry-picked rather than merged. Do not batch slices.

Gated globs: `.agenticframework/process-gates.json` — `apps/**`, `services/**`,
`.github/**`, `.githooks/**`, `scripts/**`, `pyproject.toml`, `docker-compose.yml`,
`.claude/settings.json` and others. **Not** gated: `**.md`, `.agent-rfc/**`, `docs/**`,
`ReferenceDocs/**`, `data/**`. Effective config: `kg_mode` off, `records_mode` legacy,
`registry_declared` false, `pillars` off, `artifacts` off, `guardrails` on — so the
sign-off block is not mechanically required, but `check_pillars` **is** enforced and
will refuse a design whose answers it cannot read.

---

## Outstanding, owner-only — an agent shell is hook-blocked from these

1. `.agent-rfc/designs/governance-enforcement-tenant.md` deviation **T-D1** has no
   approval id. Needs `agentsmith approve <design> <deviation>` run by the owner at a
   terminal; the entry then ends `approval: A-xxxxxxxx`.
2. `.agent-rfc/designs/agentsmith-2-0-upgrade.md` has P1–P12 as literal `TODO`. It is
   untracked. Leave it.
3. **PB-114** needs a decision: four of the five gate invariants asked for on
   2026-12-04 are AgentSmith-side and blocked by the 2026-09-17 "no further AgentSmith
   work. G2–G7 are paused" decision at `governance-enforcement-tenant.md:20`.

---

## Hard product constraints (still true)

- **PB-052** — process/ontology pass `loadedStream={firstLoadedStream(engagement) ?? streamType}`.
  Fix only if the owner asks; do not "fix" the stream tabs.
- **PB-082** — pack cloning: engagements read file baselines, copy not built, clear pack
  → "not built". Do not flip packs to published.
- **PB-107** — missing `tenant.id` returns `None`. **Do not make it raise**; do not treat
  `None` as success.
- Unset `ENVIRONMENT` is treated as production for redaction.
- Wizard: 7 labels, 6 pages; step 7 → `/engagements/[id]/review`. **PB-105** not built —
  plan S12 only makes the naming honest, it does not build step 7.
- Production workers: Temporal/Celery only. MemorySaver is dev-only.
- Seed only on a fresh DB (`eng-acme-001`). Existing DBs are not rewritten.

**Do not build:** PB-105, PB-082, PB-043 (multi-tenant hosting), PB-001 (live connector
credentials). **Do not close** until actually fixed: PB-052, PB-065, PB-107, PB-043,
PB-082, PB-105, PB-001, PB-080. PB-104 stays open as a lock.

---

## First actions for the next session

1. Read this file and `.agent-history.log` (header only — **no unresolved
   MAJOR/CRITICAL entries**).
2. Confirm HEAD. If it is not `cc6f513` or later, say so before editing.
3. `docker compose up -d postgres fuseki` if they are not up.
4. Read § S4 of the plan and land it as one commit with both trailers. Do not start S5
   in the same commit.
