# Shared-host Postgres Ops Runbook — Design Spec

**Date:** 2026-08-20  
**Status:** Approved  
**Backlog:** PB-002 (Document ops runbook for shared Postgres with other local apps)  
**Builds on:** `docker-compose.yml` Postgres host port `5434:5432`; OPERATIONS §2.3 / retire notes; `.env.example` `OTS_DATABASE_URL`

---

## Goal

Operators running OTS beside **other local Docker stacks** know how to avoid host-port collisions on `5434` and how to tear down OTS Postgres safely without wiping the wrong data.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Topology | **Separate stacks** — not one shared Postgres server / multi-DB |
| What is “shared” | Host port **`5434`** only (and host machine Docker daemon) |
| Volumes | Stay **per Compose project** (default: directory-derived project name → `*_postgres-data`) |
| Code / compose change | **None** this slice (no `COMPOSE_PROJECT_NAME` pin) |
| Fuseki / Keycloak ports | Out of scope except one-line “same pattern if bind fails” |
| PB-001 connectors | Unrelated — leave alone |

---

## Deliverable

New **OPERATIONS.md** subsection under Provision (recommended id **§2.4 Shared host / Postgres**):

1. **Assumption** — Other apps use their own `docker compose` projects; they may also bind host `5434`.
2. **Symptom** — `docker compose up` fails with port already allocated / address in use on `5434`.
3. **Diagnose** — Identify listener (`docker ps` filtering published `5434`, or OS `lsof`/`ss` as appropriate).
4. **Remediate (pick one)**  
   - Stop the other stack’s Postgres (or that compose project), **or**  
   - Remap OTS host port (e.g. `"5435:5432"` in `docker-compose.yml`) and set  
     `OTS_DATABASE_URL=postgresql+psycopg://ots:ots@localhost:5435/ots` for host-run API.
5. **Volumes** — Explain default named volume is project-scoped; OTS data is **not** automatically shared with sibling apps. Do not assume a single `postgres-data` across repos.
6. **Teardown safety**  
   - Prefer `docker compose stop postgres` (or stop the three infra services) to free port without removing volumes.  
   - `docker compose down` removes containers/network; volumes usually remain.  
   - `docker compose down -v` **deletes** OTS `postgres-data` (and other project volumes) — only when intentional wipe of **this** project.
7. Cross-link existing retire note that already warns about shared volume drops.

Light pointers only:

- **SPECS.md** — one line under local infra / ops: host Postgres on `5434`; see OPERATIONS §2.4 for multi-app host conflicts.
- **UserManual.md** — one line near infra start pointing at OPERATIONS §2.4 if port busy.
- **PRODUCT_BACKLOG → ARCHIVE** for PB-002 with date + evidence (OPERATIONS §2.4).

---

## Out of scope

- Pinning `COMPOSE_PROJECT_NAME=ots` in compose / `.env` (optional follow-up)
- Running multiple apps against one Postgres instance / multiple databases
- Changing default host port away from `5434` in repo
- Automated scripts or CI checks for port conflicts
- Documenting every sibling Aqlaar app’s compose layout by name

---

## Done when

- [ ] OPERATIONS §2.4 (or equivalent) covers diagnose, remap, volume isolation, teardown safety
- [ ] SPECS + UserManual one-line pointers
- [ ] PB-002 archived with date + evidence
- [ ] No compose / application code changes required for “done”

---

## Spec self-review

- Separate-stacks topology locked; no shared-server creep.
- Docs-only; no silent compose rename.
- Teardown `-v` risk called out explicitly.
