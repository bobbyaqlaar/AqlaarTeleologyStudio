# Ontology-Teleology Studio — Product Backlog

**Purpose:** Remaining (open) product work.  
**Completed work:** [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md)

---

## Governance (mandatory)

1. **Open items only** live in this file.
2. When an item is **completed**, move it from **this file → [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md)**  
   (record completion date + short evidence).  
   Do **not** move archive → backlog.
3. Prefer small, testable IDs (`PB-###`). Update status in place while in progress; move only when done.
4. Design detail may still live under `docs/superpowers/specs/`; this file is the product queue.

---

## Priority bands

| Band | Meaning |
|------|---------|
| **P0** | Blocks demos / production-like use |
| **P1** | Core product objective / high user value |
| **P2** | Quality, depth, polish |
| **P3** | Post-v1 / research |

---

## P0 — Environment & connectors

| ID | Item | Status | Notes |
|----|------|--------|-------|
| PB-001 | Set live Salesforce / Jira credentials in `.env` | Open | Operator action when accounts exist — see `.env.example` + OPERATIONS §2.2; connect returns 503 until set |

---

## P1 — Product features

| ID | Item | Status | Notes |
|----|------|--------|-------|
| — | *(none open)* | — | Core P1 slices shipped; see archive |

---

## P2 — Quality & platform

| ID | Item | Status | Notes |
|----|------|--------|-------|
| PB-036 | Unify remaining `services.api.*` imports to bare `db_models` / `agent_schedule` convention | Open | Follow up in `services/api/agents_router.py` and `services/api/engagements_router.py` so `pytest services/api/tests` collection stays green under `uvicorn --app-dir`; keep `services/api/agent_schedule.py` bare-import comment as current guardrail |
| PB-037 | Required-mode UI reads should fail auth cleanly, not fall back to in-memory mocks on 401 | Open | Evidence: `SPECS.md` §3.1 service boundary says `lib/api/*` talks to FastAPI (no mock); current reads around `apps/web/lib/api/backend.ts` + session demo headers still feel like offline mock fallback |

---

## P3 — Post-v1

| ID | Item | Status | Notes |
|----|------|--------|-------|
| PB-040 | Live crawl of standards bodies (vs local PCF PDFs) | Open | Industry agent today syncs local `ReferenceDocs` |
| PB-041 | Additional vertical frameworks (BIAN, Microsoft CDM, …) | Open | Beyond APQC + eTOM/SID seed |
| PB-042 | Unsupervised autonomous agents (non draft-then-verify) | Open | Explicitly out of current scope |
| PB-043 | Multi-tenant hosted deployment + hardened auth | Open | Dev Keycloak only today |

---

## Suggested next slice

1. **PB-001** — SF/Jira creds (ops only when accounts exist).

---

## Related

- [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md) — done items  
- [OPERATIONS.md](./OPERATIONS.md) — how to run / maintain  
- [SPECS.md](./SPECS.md) — architecture  
- [UserManual.md](./UserManual.md) — usage  
