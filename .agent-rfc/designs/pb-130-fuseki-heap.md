---
status: active
scope:
  - docker-compose.yml
  - .github/workflows/ci-python-fastapi.yml
  - services/api/tests/test_ci_workflow_refs.py
  - .agent-rfc/measurements/pb-130/**
  - docs/PRODUCT_BACKLOG.md
  - docs/BURNDOWN.md
  - docs/review-levers.md
  - docs/OPERATIONS.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-130 (owner's remedy) — bound Fuseki's heap, measured

## Problem

PB-130 (`.agent-rfc/designs/pb-130-model-call-stalls-api.md`, 2026-12-12)
measured the e2e stall as **host memory**: 8 GB unified; a 4 GB Docker VM with
Fuseki at **2.0 GB** of it; the model 3.2 GB; Fuseki-direct reads up to 8.9s and
Postgres-direct 3.7s while a model call ran. On 2026-12-20 the owner chose the
remedy: **shrink the Docker VM allotment / Fuseki heap**.

**Measured 2026-12-20**, this machine (8 GB, Docker VM 4,106,539,008 bytes,
AgentSmith 4.1.2), raw data and harness in `.agent-rfc/measurements/pb-130/`:

- **Fuseki runs with `-Xmx4G`** — the image's default (`/jena-fuseki/fuseki-server:105`,
  `JVM_ARGS=${JVM_ARGS:--Xmx4G}`), a heap ceiling equal to the whole Docker VM;
  `docker-compose.yml` sets no `JVM_ARGS` and no memory limit.
- **The `ots` dataset is `dbType: mem`** (`fuseki_client.ensure_dataset`): every
  triple lives in that heap. All 17 thesauri are **166,357 triples**.
- The Docker VM also holds eight containers of other projects
  (`agenticframework-*`, `track-a-*`, `glpi-*`), ≈ 600 MiB.

**Sizing** — recreate Fuseki at a ceiling, load all 17 thesauri into a scratch
in-memory dataset (`pb130scratch`, deleted after; `ots` untouched), run 51
searches, sample container memory:

| `-Xmx` | load | searches | peak container MiB | result |
|--------|------|----------|-------------------:|--------|
| 4G (default) | 11.1s | 11.5s | 1,069 | ok |
| 1g | 11.9s | 8.7s | 868 | ok |
| 512m | 13.8s | 9.6s | 736 | ok |
| 384m | 10.0s | 7.6s | 672 | ok |
| 256m | 10.8s | 14.3s | 556 | ok, searches slower |
| 192m | — | — | 487 | **`OutOfMemoryError: Java heap space`**, load aborted |

**Pressure** — PB-130's harness, rebuilt: thesauri loaded, the model warm, one
`qwen3:4b` generation of 1,500 tokens (170–247s), Fuseki and Postgres probed
**directly** once a second, `vm_stat` swap-outs; eight runs, alternating:

| `-Xmx` | runs | Fuseki MiB | Fuseki max stall | Postgres max | swap-outs |
|--------|-----:|-----------:|-----------------:|-------------:|----------:|
| 4G | 3 | 1,026 / 1,198 / 1,376 | 2.96 / 1.36 / 1.12s | 0.62 / 0.78 / 0.36s | 436k / 262k / 598k |
| **1g** | 2 | **1,073 / 1,098** | 3.28 / 3.38s | 0.96 / 0.36s | 369k / 258k |
| 512m | 3 | 894 / 834 / 915 | **18.49 / 19.20** / 3.97s | 1.00 / **3.80** / 0.30s | 263k / 921k / 266k |

What this says, and does not:

- **512m is harmful**: two of three runs stalled Fuseki ~19s and Postgres up to
  3.8s — a heap near its ceiling collecting continuously while the host swaps.
  A "shrink" chosen without measuring would have made the e2e stall worse.
- **1g bounds Fuseki** at ≈ 1.1 GB container memory with latency inside the
  default's noise; the default ranged 1.0–1.4 GB in three minutes and reached
  **2.0 GB** in PB-130's measurement.
- **Today's runs did not reproduce PB-130's severity** (8.9s / 3.7s, `progress`
  22–40s; those had Fuseki at 2.0 GB and the API running). So this cap
  removes one growth path; it is **not shown** to remove the stall. The larger
  terms are outside this repository: the model (3.2 GB) and the Docker VM's
  4 GB allotment, which the owner sets in Docker Desktop.

## Approach

1. `docker-compose.yml`, service `fuseki`: `JVM_ARGS: "-Xmx1g"`, with a comment
   citing the sizing (OOM at 192m, slower at 256m, harmful under pressure at
   512m) so nobody "shrinks it further" blind.
2. `.github/workflows/ci-python-fastapi.yml`, service `fuseki`: the same
   `JVM_ARGS`, so the API suite runs against the heap a developer runs
   (`environment-parity`) — CI is then the measurement that the whole suite
   passes under the ceiling.
3. **Test** (`test_ci_workflow_refs.py`): both files declare `JVM_ARGS` for
   Fuseki, the same value, with an `-Xmx` of at least 256m (the measured floor
   below which searches degrade; 192m fails) — text-scanned like its
   neighbours. Red before the two edits.
4. **The Docker VM allotment is not changed here**: it is a Docker Desktop
   setting on the owner's machine (Settings › Resources › Memory), outside the
   repository, and the VM also serves other projects. Recorded as the owner's
   step in `docs/OPERATIONS.md` and the handoff, with the measured numbers to
   size it.
5. PB-130 **stays open**: the cap is landed and measured; whether the e2e
   journey now finishes on this host is unmeasured. Its status says so.

## Pillars

- P1 applies — owner-decided remedy (2026-12-20); this record precedes the edits; paths checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — no package; one environment variable the image already reads. Harness kept in `.agent-rfc/measurements/pb-130/` (ruff-clean), so the next measurement does not rebuild it.
- P3 gap — PB-103. No model call emits a span; this was measured with probes and `vm_stat`, as before.
- P4 applies — the parity test is red before both edits and green after; each assertion mutated (value differs between the files; one file drops it; `-Xmx192m`), confirmed by sha256 and restored. The API suite run locally against Fuseki at `-Xmx1g`.
- P7 n/a — no application code.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call added; the model call is the load generator only.
- P11 n/a — reads this repository's files and local services.
- P12 applies — the harness reads credentials from `.env` by name and prints none; no credential in any record.
- P13 applies — no check weakened; a ceiling is added, sized above the measured failure point with a margin, and pinned by a test.
- P14 n/a — no fixture or baseline pinned to heap behaviour.
- P15 applies — the record says what the cap does **not** prove (the stall), and PB-130 stays open rather than reading as fixed.
- P16 applies — if 1g is ever too small for a larger dataset, Fuseki answers `OutOfMemoryError` → HTTP 500, which the API already surfaces as a Fuseki error (not a silent empty result); the comment names the measured floor to raise from.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — CI's Fuseki gets the developer's heap.
- `gate-integrity` — the choice is the measured one; the naive one (512m) was measured harmful and is recorded so.
- `ambiguous-signals` — "the cap landed" is not "the stall is gone"; PB-130 stays open.
- `pin-unremovable-duplicates` — the value lives in compose and CI; the test parses both.
- `failure-mode-visibility` — the floor and the failure (OOM → 500) are written where the value is set.
- `minimal-host-dependency` — the VM allotment is the owner's machine setting; documented, not assumed.
