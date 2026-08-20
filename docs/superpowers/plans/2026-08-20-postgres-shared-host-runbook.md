# Shared-host Postgres Ops Runbook — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Document how operators avoid Postgres host-port `5434` clashes with other local Docker stacks and tear down OTS volumes safely.

**Architecture:** Docs-only. Add OPERATIONS §2.4 with diagnose / remap / volume / teardown guidance; one-line SPECS + UserManual pointers; archive PB-002. No compose or application code changes.

**Tech Stack:** Markdown (`docs/OPERATIONS.md`, `SPECS.md`, `UserManual.md`, backlog/archive).

**Spec:** `docs/superpowers/specs/2026-08-20-postgres-shared-host-runbook-design.md`

## Global Constraints

- Topology: **separate stacks** — not one shared Postgres / multi-DB.
- What is shared: host port **`5434`** only (plus host Docker daemon).
- Volumes: stay **per Compose project** (directory-derived name → `*_postgres-data`).
- **No** compose / app code changes; **no** `COMPOSE_PROJECT_NAME` pin this slice.
- Fuseki / Keycloak: at most one-line “same pattern if bind fails”.
- Default OTS host port in repo stays **`5434`**.

---

## File map

| File | Role |
|------|------|
| `docs/OPERATIONS.md` | New §2.4; tighten §7 volume wording; optional §8 incident row |
| `docs/SPECS.md` | One-line pointer under §3.4 |
| `docs/UserManual.md` | One-line pointer near §1.1 |
| `docs/PRODUCT_BACKLOG.md` | Remove PB-002; update Suggested next |
| `docs/PRODUCT_ARCHIVE.md` | Archive PB-002 with date + evidence |

---

### Task 1: OPERATIONS §2.4 Shared host / Postgres

**Files:**
- Modify: `docs/OPERATIONS.md` (insert after §2.3 / before `## 3. Bootstrap`; update §7 retire note; add §8 row)

**Interfaces:**
- Produces: heading `### 2.4 Shared host / Postgres` with all seven spec topics
- Consumes: existing §2.3 ports table; §7 stop commands

- [ ] **Step 1: Insert §2.4 after the §2.3 sanity block (after line ~97, before `## 3. Bootstrap`)**

Exact content to insert:

```markdown
### 2.4 Shared host / Postgres

Other local apps usually run as **separate** Compose projects. They do **not** share OTS’s Postgres container or volume. What they can collide on is the **host port** `5434`.

**Symptom:** `docker compose up -d postgres` fails with “port is already allocated” / “address already in use” for `0.0.0.0:5434`.

**Diagnose — who owns 5434?**

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}' | grep 5434 || true
# macOS alternative:
# lsof -nP -iTCP:5434 -sTCP:LISTEN
```

**Remediate (pick one):**

1. **Stop the other stack’s Postgres** (or that whole compose project) so `5434` is free, then re-run OTS `docker compose up -d postgres …`, **or**
2. **Remap OTS only** — in this repo’s `docker-compose.yml`, change the postgres ports line from `"5434:5432"` to e.g. `"5435:5432"`, then point the **host-run** API at the new port:

```bash
OTS_DATABASE_URL=postgresql+psycopg://ots:ots@localhost:5435/ots
```

(Container-to-container URL inside Compose stays `postgres:5432` — only the **host** publish port and host `OTS_DATABASE_URL` change.)

Fuseki (`3030`) / Keycloak (`8081`) use the same diagnose/remap pattern if another stack binds those ports.

**Volumes (not shared across apps):** Compose names volumes as `<project>_postgres-data` (project defaults to the directory name, e.g. `ots_postgres-data`). Sibling repos get **their own** volumes. Do not assume one global `postgres-data`.

**Teardown safety:**

| Command | Effect |
|---------|--------|
| `docker compose stop postgres` (or `stop postgres fuseki keycloak`) | Frees host ports; **keeps** volumes |
| `docker compose down` | Removes containers/network for **this** project; volumes usually remain |
| `docker compose down -v` | **Deletes** this project’s volumes (OTS Postgres data wipe) — only when intentional |

Always run compose from the **OTS** repo root so the project name matches the stack you mean to change. See also §7 Retire / cleanup.
```

- [ ] **Step 2: Fix §7 misleading “shared volume” sentence**

Replace:

```markdown
**Do not** drop the shared Postgres volume without coordinating with other local apps using the same compose project.
```

With:

```markdown
**Do not** run `docker compose down -v` unless you intend to wipe **this** project’s volumes (see §2.4). Sibling apps on the same host use separate Compose projects/volumes; they only collide on host ports.
```

- [ ] **Step 3: Add §8 incident row**

After the Ontology unavailable row (or at end of the table), add:

```markdown
| Postgres port bind fails | Another stack published host `5434` | See §2.4 — stop other Postgres or remap OTS port + `OTS_DATABASE_URL` |
```

- [ ] **Step 4: Self-check OPERATIONS**

Run:

```bash
rg -n "2\.4 Shared host|5435:5432|down -v|ots_postgres-data" docs/OPERATIONS.md
```

Expected: matches for heading, remap example, teardown `-v`, volume naming.

- [ ] **Step 5: Commit**

```bash
git add docs/OPERATIONS.md
git commit -m "$(cat <<'EOF'
docs(ops): add shared-host Postgres runbook §2.4

EOF
)"
```

---

### Task 2: SPECS + UserManual pointers + archive PB-002

**Files:**
- Modify: `docs/SPECS.md`
- Modify: `docs/UserManual.md`
- Modify: `docs/PRODUCT_BACKLOG.md`
- Modify: `docs/PRODUCT_ARCHIVE.md`

**Interfaces:**
- Consumes: OPERATIONS §2.4 from Task 1
- Produces: backlog clean of PB-002; archive row dated **2026-08-20**

- [ ] **Step 1: SPECS §3.4 — one line under the infra table**

Immediately after the §3.4 services table (after Keycloak/api rows, before `## 4. Data model`), add:

```markdown
Host Postgres publishes **`5434`**. If another local stack already binds that port, see [OPERATIONS §2.4](./OPERATIONS.md) (diagnose / remap; volumes stay per Compose project).
```

- [ ] **Step 2: UserManual §1.1 — one line after the ports table**

After the Postgres row table (after line with `localhost:5434`), before `### 1.2 API server`, add:

```markdown
If `docker compose up` fails because port `5434` is busy, see [OPERATIONS §2.4](./OPERATIONS.md).
```

- [ ] **Step 3: Archive PB-002**

In `docs/PRODUCT_BACKLOG.md`:

- Delete the PB-002 row from the P0 table (leave PB-001).
- Update **Suggested next slice** to drop PB-002; keep PB-034 then PB-001 (and any remaining items).

In `docs/PRODUCT_ARCHIVE.md`, add a row (near other PB-* ops/docs entries in the Phase 2 / product table or equivalent open list):

```markdown
| PB-002 | Document ops runbook for shared Postgres with other local apps | 2026-08-20 | Spec: `docs/superpowers/specs/2026-08-20-postgres-shared-host-runbook-design.md`; OPERATIONS §2.4 (port diagnose/remap, per-project volumes, teardown); SPECS + UserManual pointers |
```

- [ ] **Step 4: Verify checklist**

```bash
rg -n "2\.4|PB-002" docs/OPERATIONS.md docs/SPECS.md docs/UserManual.md docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md
```

Expected:

- OPERATIONS / SPECS / UserManual reference §2.4
- PRODUCT_BACKLOG has **no** open PB-002 row
- PRODUCT_ARCHIVE has PB-002 dated 2026-08-20
- `git diff --stat` shows **docs only** (no `docker-compose.yml`)

- [ ] **Step 5: Commit**

```bash
git add docs/SPECS.md docs/UserManual.md docs/PRODUCT_BACKLOG.md docs/PRODUCT_ARCHIVE.md
git commit -m "$(cat <<'EOF'
docs: archive PB-002 shared-host Postgres runbook

EOF
)"
```

Also stage the design spec if not yet committed:

```bash
git add docs/superpowers/specs/2026-08-20-postgres-shared-host-runbook-design.md
# include in the archive commit if still untracked, or a prior docs commit
```

---

## Spec coverage self-review

| Spec requirement | Task |
|------------------|------|
| §2.4 assumption / symptom / diagnose / remediate | 1 |
| Volumes per project | 1 |
| Teardown stop / down / down -v | 1 |
| Cross-link §7 | 1 |
| SPECS + UserManual pointers | 2 |
| Archive PB-002 | 2 |
| No compose/code changes | both (verify Step 4 Task 2) |

## Placeholder scan

None — headings, commands, and archive row text are concrete.

## Type consistency

N/A (docs-only). Section id **§2.4** used consistently across files.
