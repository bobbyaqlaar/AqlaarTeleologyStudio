# Review — PB-140, clone a template pack into an engagement

Design: `.agent-rfc/designs/pb-140-clone-pack.md`. Levers: `docs/review-levers.md`.

Red first: on `dfdf477` with only the new test file, 25 of its 32 tests failed (501, 404 and 405 answers). The 7
that passed cover the gate PB-100 had already built.

## Pass 1 — findings: 4

Scope: by reading — the code diff, the new tests, the migration, against all seven groups.

1. **`every-line-earns-its-place`: the pure copy rewrote the pack's dependencies and nothing read them.** The
   pack row stores template ids, as lineage. The rewrite is gone and the docstring says which ids stay.
2. **`out-of-order-and-repeated`: removing a pack while a clone that needs it is being written had no test.**
   The lock covered it. A test holds the clone open and the removal waits, then answers 409.
3. **`declared-vs-enforced`: the design promised two spans and no test looked for them.** One does now.
4. **`test-that-cannot-fail`: the order of the list, the order of the elements and the engagement's
   `updated_at` could each change unnoticed.** All three are asserted.

Run after this pass, on throwaway databases:

- The migration goes up, down and up; Alembic finds no difference between it and the models for these tables.
- The steps written in `docs/OPERATIONS.md` were followed with the real CLI and API on the retail pack: draft
  refused with two reasons, published and stored as version 2, cloned (201), cloned again (409).
- The largest pack (health insurance payor, 2,146 components) is copied in 0.56 s and read back in 0.07 s,
  1.5 MB of JSON.

## Pass 2 — findings: 1

Scope: every new assertion and every new line of source, by mutation on throwaway copies of the tree.

1. **`test-that-cannot-fail`: the comparison of a clone with its template could not see a missing prefix.** It
   stripped the engagement's prefix from both sides, so a reference left pointing at the template passed. The
   test now builds the value each reference must have and compares it whole.

Mutations: 78 defects planted in the source, 77 fail a test. The survivor, the clone route opened to
stakeholders, changes nothing: the locked read behind it checks for a consultant again and gives the same 403.
Each of the 102 assertions in the new file was negated in turn, and each fails. One planted defect ("a clone
touches the goals") survived at first because it wrote the value that was already there; with a changing value
it fails, and so does its twin for the removal.

## Pass 3 — findings: 0

Scope: the whole diff again with the fixes, the docs, and what the copy rewrites. Pattern signatures in
`ots.stottr`: components and edges take no argument that names another element, only axioms do, so rewriting
`args` for axioms alone is complete. Engagement ids are `eng-` and eight hex digits, or the two seeded ones; none has a dot, so two
engagements cannot make the same clone id. No use of the removed names is left.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the PB-100 gate, load_pack, its dependency walk, the pack models and the locked consultant read are reused; the old clone entry is gone.
Group 2 · Quality / safety            [x] checked — no secret; SQL is parameterised; ids and references are the only values rewritten.
Group 3 · Architecture / hygiene      [x] checked — five tables, one writer, one pure rewrite, one migration that goes up and down. No package.
Group 4 · Process                     [x] checked — design first, tests red first. Not pushed.
Group 5 · Intuitive UI                [x] checked — no screen in this slice (owner); a refusal lists every reason in words. Screens are PB-167.
Group 6 · Signal integrity            [x] checked — nothing is written on a refusal; the packs a clone brought along are in the answer and in the audit log.
Group 7 · Auth & session integrity    [x] checked — 404 outside the engagement, 403 for stakeholders on clone and removal, checked again under the lock.

Tests added:           test_engagement_packs.py (34); test_pack_clone.py: the 501 expectation is now 201
Mutation-checked:      yes — 77 of 78 planted defects fail a test; the survivor changes nothing (pass 2). All 102 new assertions negated, all fail. Baseline green, sources unchanged by sha256.
Fixtures re-pinned:    KG fixture rebuilt with the change staged.
Gates run:             2026-12-30 on dfdf477 + this change.
                         API     788 passed, 2 skipped, but not in one clean run: in the full run (three shards) Fuseki was OOM-killed and 56 tests failed, all in four files that use it (test_alignment_seeds, test_data_model_durability, test_ontology_add_class, test_step3_data_model). Those files, run again alone: 79 passed, 1 skipped. "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         web     npm test: 304 passed   tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         ruff 0.15.20  check: All checks passed!   format --check: ok
                         e2e     --workers=1, both projects: 66 passed in 7.8 min
                         production build: not run, no web file changed
                         burndown: MATCH
                         CI on `9de006a`, after the push: AgentSmith gates, CI: Web and CI: Python/FastAPI green.
```
