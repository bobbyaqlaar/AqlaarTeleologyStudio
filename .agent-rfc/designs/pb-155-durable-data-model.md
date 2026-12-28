---
status: active
scope:
  - services/api/fuseki_client.py
  - services/api/ontology_router.py
  - services/api/engagements_router.py
  - services/api/process_model_router.py
  - services/api/main.py
  - services/api/tests/**
  - apps/web/config/endpoints.json
  - apps/web/lib/config/endpoints.ts
  - apps/web/lib/config/endpoints.test.ts
  - apps/web/playwright.config.ts
  - apps/web/e2e/lib/drop-e2e-dataset.ts
  - docker-compose.yml
  - .agent-rfc/measurements/pb-155/**
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/BURNDOWN.md
  - docs/OPERATIONS.md
  - docs/SPECS.md
  - docs/UserManual.md
  - docs/manual-test-script.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-155 — the data model survives a Fuseki restart

## Problem

`FusekiClient.ensure_dataset` creates `ots` with `dbType: mem`. A restart, or an
OOM kill (PB-130), loses every added concept, link, mapping and promoted seed, and
`_fill_if_empty` then loads the template again, so nobody is told.

Measured 2026-12-28 on a throwaway container (`stain/jena-fuseki:5.1.0`,
`-Xmx1g`, amd64 emulated on this Mac), harness and raw data in
`.agent-rfc/measurements/pb-155/`. All 17 thesauri loaded, medians:

| | mem, 200 graphs | TDB2, 200 | TDB2, 2,500 |
|---|---:|---:|---:|
| load 17 thesauri | 16.5s | 17.4s | 18.3s |
| container after the work | 767 MiB | 635 MiB | 600 MiB |
| search a thesaurus | 0.65s | 0.27s | 0.35s |
| read a data model | 0.26s | 0.17s | 0.16s |
| add a concept | 0.09s | 0.09s | 0.09s |
| load a template | 0.06s | 0.13s | 0.31s |
| clear a graph | 0.09s | 0.16s | 0.21s |
| list the graphs | 2.35s | 0.79s | **1.87s** |
| list the graphs, index only | — | — | 0.16s |
| `ancestor_map` | 0.29s | 0.32s | **1.77s** |
| disk | 0 | 142 MB | 405 MB |
| kept after `docker restart` | **0 of 181** | 181 of 181 | 181 of 181 |
| kept after SIGKILL | **0 of 181** | 181 of 181 | 181 of 181 |

SIGKILL during writes, three rounds: 21 adds acknowledged, 0 lost.

A second TDB2 run at 2,500, with two Fusekis on a busier machine, left the
container at 1,019 MiB and was slower throughout, so read the table as one run each.
The browser suite, which grew the in-memory Fuseki to 2.2 to 2.6 GiB (PB-130), took
the stored one to 1.62 GiB.

So `-Xmx1g` stays. What gets worse is what reads **every** graph, because graphs
now add up instead of vanishing at each restart. `ancestor_map` is also wrong
there: another client's `subClassOf` counts as this engagement's. Old and new query
alternating in one run at 2,500 (`reads.py`): listing 1.04s → **0.10s**,
`ancestor_map` 1.59s → **0.13s**.

## Approach

1. **A new dataset, `ots-tdb2`, created with `dbType: tdb2`.** Fuseki's own
   template puts it in `/fuseki/databases/ots-tdb2`, on the `fuseki-data` volume.
   The name changes because Fuseki does not say what type a dataset is:
   `ensure_dataset` sees `ots`, and would keep an in-memory one for ever. Under a
   new name no in-memory dataset can be waiting, no container or volume changes,
   and the old data stays where it is until someone deletes it.
2. **Moving an existing machine** is a written step (OPERATIONS), not code: with
   the API stopped, save `ots` as N-Quads, create `ots-tdb2`, load, compare the
   counts, start the API; delete `ots` last. A new machine needs nothing.
   Skipping it loses what the next restart would have lost.
3. **Templates** are copied into an engagement's graph when it is first opened, and
   from then on belong to the engagement. A newer template file does **not** change
   it: that would erase the consultant's work. `POST …/initialize?force=true`
   replaces it on purpose. The branch in `_load_ontology_payload` that reloads the
   template over a graph with concepts but no relationships is **removed**: every
   template has relationships and no route deletes one, so it could only destroy.
4. **Thesauri** are ours, not the consultant's, so a stored copy follows its file.
   The PUT carries the file's SHA-256 as one triple in the same graph and the same
   transaction; `ensure_thesaurus_loaded` loads again when that digest is not
   there. Today it loads only an empty graph, which a restart used to hide.
5. **Whole-store reads.** `list_graph_uris` reads the graph index only.
   `ancestor_map` takes the engagement id and reads that engagement's graphs and
   the thesauri.
6. **Graphs of deleted engagements.** Delete already clears them. When Fuseki was
   down, or the API stopped between the two steps, the next Fuseki restart used to
   finish the job. Now the API does, at startup: for each engagement with an
   `engagement.deleted` audit event **and no row in Postgres**, clear what the store
   still holds under its prefix. It acts only on recorded deletions, never on "not
   in this database": an API pointed at an empty Postgres must not wipe the models.
7. **Tests get their own datasets.** The API suite sets `ots-test-<pid>` and
   deletes it at the end, and first removes those whose process is gone. The
   browser suite's two API servers use `ots-e2e`, and a global teardown deletes it.
   Both are TDB2, as in use. CI's Fuseki lives for one job.
8. **Backup and restore** in OPERATIONS: `/$/backup`, copy it off the volume,
   restore into an empty dataset, with the Postgres dump of the same moment; and
   `/$/compact`, because TDB2 does not give space back by itself.

Rejected: keeping the name and changing the dataset's configuration in place
(needs the container's files changed, and an unmoved machine stays in memory with
no sign); copying `ots` over inside `ensure_dataset` (permanent code for one
move, and a half-finished copy would look complete).

## Pillars

- P1 applies — owner decided the slice on 2026-12-28; this record precedes the code.
- P2 applies — Fuseki's own TDB2 template and admin API; no new service, one small test-only file.
- P3 gap — PB-103: this repo's API emits no spans per store call; not changed here.
- P4 applies — red first through the API with a real restart; every new assertion mutated.
- P7 applies — new DB reads run in `asyncio.to_thread`; no `any` in TypeScript.
- P8 n/a — no telemetry is added or changed.
- P9 n/a — no agent orchestration.
- P10 n/a — no model call.
- P11 applies — no new outside text reaches SPARQL; graph names are matched in Python and passed through `_iri`-safe names from the store or the stream list.
- P12 applies — credentials from the environment only; the teardown and the documented commands name variables, never values.
- P13 applies — no gate, baseline or threshold changes; the restart test is opt-in and its skip says so by name.
- P14 applies — knowledge-graph fixture rebuilt; the endpoint test that pins `ots` is re-pinned to `ots-tdb2`.
- P15 applies — "stored copy is current", "out of date" and "absent" were one answer (not empty); the digest separates them.
- P16 applies — a leftover that cannot be cleared at startup is logged and tried at the next start; startup goes on, as for the other checks there.

## Deviations

None.

## Dependencies

None added, direct or transitive.

## Levers

- `environment-parity` — the tests run on TDB2, the storage in use.
- `ambiguous-signals` — "holds something" is no longer read as "holds the current file".
- `when-the-fallback-fails` — a failed startup clear is retried, not forgotten.
- `grep-for-siblings` — every query without a fixed graph was looked at: `list_graph_uris` and `ancestor_map` change; `demote_seed` is bound to one seed and filtered to the engagement.
- `out-of-order-and-repeated` — two loaders of one thesaurus write the same bytes; a second startup clear finds nothing.
- `docs-match-behaviour` — the "kept in memory" limits go from five documents.
