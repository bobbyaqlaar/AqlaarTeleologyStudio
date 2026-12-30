# Review — pb-155-durable-data-model

Design: `.agent-rfc/designs/pb-155-durable-data-model.md`

**Files:** `fuseki_client.py`, `ontology_router.py`, `engagements_router.py`,
`process_model_router.py`, `main.py`, `conftest.py`, one new API test file and two
changed; `endpoints.json`, `endpoints.ts` and its test, `playwright.config.ts`, one
new teardown; `docker-compose.yml`; measurements; docs, `handoff.md`, the
knowledge-graph fixture. All in scope.

## Measurements

- **Red first**, through the API with a real `docker restart`: the added concept was
  not in the reply. Green after; red again, on that assertion, with `mem` put back.
- **Storage, speed, memory, SIGKILL:** the design's table; raw data and harness in
  `.agent-rfc/measurements/pb-155/`, taken on a throwaway container.
- **Mutations:** API 25 in private copies, web 5 in place, sha256 checked. All fail.
- **Rehearsed on the throwaway container with real data:** move, backup, restore,
  compaction; 33,782 triples after each.
- **This machine, with the owner's yes:** `ots-tdb2` created and loaded, 33,782
  triples before and after a restart, then the old, empty `ots` deleted. The
  container and the volume were not recreated.
- **Browser suite:** Fuseki peaked at 1.62 GiB; `ots-e2e` was gone afterwards and
  `ots-tdb2` was not.
- **Knowledge graph impact:** `kg:80a646af2fe9`.
- **Not measured:** a real model; a heap below 1g with stored data; native amd64;
  CI, which starts no job (billing).

**An accident, recorded:** a mistyped command started three whole API suites at once.
The Docker VM ran out of memory and both Fusekis were OOM-killed at 10:59 and 11:04
UTC, the owner's among them, still in memory. A full copy from 10:45, the last request
in its log, was loaded back after the owner's yes. The first run of the final gates
also failed one test (503): an empty count took 138 s with load at 22, the web build
and another session beside it. In the full rerun without the build all passed, and
`/$/ping`, which reads no data, took over 20 s at the peak, so the host stalled.

## Pass 1 — findings: 5

1. **`test-that-cannot-fail`: the first mutation run reported 26 kills and had run no
   test.** The copy lacked `README.md`, so `uv` failed. The runner now needs a green
   baseline and a named failure. One mutant that deletes other runs' datasets also
   disturbed its neighbours; the kills it could have caused were repeated apart.
2. **`when-the-fallback-fails`: the startup clear read `graphs_not_cleared`.** An API
   that stopped between the two steps of a delete never wrote it. It reads
   `engagement.deleted` now. Found by the one mutant that survived.
3. **`failure-mode-visibility`: what startup cleared was logged at `info`, which this
   API does not print.** It is a warning now.
4. **`test-that-cannot-fail`: no test noticed the process-model route asking about
   the wrong engagement.** Added.
5. **`ambiguous-signals`: the two read fixes looked slower than they are**, because
   two separate runs were compared and untouched operations differed by 4 to 6 times.
   `reads.py` alternates old and new in one run. The memory figure is now a range.

## Pass 2 — findings: 0

Scope: the whole diff after those fixes, code, tests and docs, all seven groups.

## Pass 3 — findings: 1

1. **`failure-mode-visibility`: `crash.py` swallowed the error that ends a round**,
   so another failure would have passed for the kill. Found by the commit gate, and
   missed by Pass 2. It is printed now. The recorded result predates this line; each
   round ended with adds acknowledged and the container killed.

## Pass 4 — findings: 0

Scope: every `except` in the diff, and the measurement scripts read again. The others
log, record, warn, or stand where the reason is written beside them.

Declared, not fixed:

- Nothing schedules a backup or a compaction. The steps are written; Postgres has no
  schedule either.
- Fuseki's container has no restart policy, so an OOM kill still needs `docker start`.
- Someone reading a data model in the instant its engagement is deleted can put the
  template back; the next API start clears it.
- A concept mapped to a thesaurus entry that a newer file drops keeps the mapping.
- A template that improves does not reach processes already opened. By design.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one graph listing and one prefix test serve delete, startup and subtype reads.
Group 2 · Quality / safety            [x] checked — startup clears only audited deletes without a row; tests cannot reach the real dataset.
Group 3 · Architecture / hygiene      [x] checked — no package, no migration; five documents no longer say "in memory".
Group 4 · Process                     [x] checked — design first; owner asked before the container and the deletion; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed; the manual's limit is removed.
Group 6 · Signal integrity            [x] checked — current, out of date and absent thesauri are told apart; the skipped restart test names itself.
Group 7 · Auth & session integrity    [x] checked — no session code touched; no route added.

Tests added:           test_data_model_durability.py (+10, +1 opt-in), test_engagement_delete.py (+1), endpoints.test.ts (+1)
Mutation-checked:      yes — 30; all fail.
Fixtures re-pinned:    KG fixture rebuilt; test_endpoints_config.py to ots-tdb2.
Gates run:             2026-12-28 on 5157f57 + this change.
                         API     641 passed, 2 skipped (630 and 1 before), three shards; "LIVE OLLAMA TEST: NOT RUN"
                         restart test, opted in on the throwaway container: 1 passed
                         web     npm test: 295 passed (294 before)
                         ingest  18 passed
                         tsc --noEmit: 0   lint: 14 errors, 9 warnings (ratchet 14)   next build: exit 0
                         ruff 0.15.20  check: All checks passed!   format --check: 196 files already formatted
                         e2e     --workers=1, both projects: 47 passed in 10.6 min (47 before), Fuseki restarted first
                         Not checked by CI.
```

## Pass 5 — findings: 0

Scope: PB-105 against this design, by reading the change in `engagements_router.py`, `main.py`, `test_handoff.py`. The sign-off above is for this design's own work and is not repeated.

No Fuseki call was added, changed or removed. The pack reads Postgres only.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
