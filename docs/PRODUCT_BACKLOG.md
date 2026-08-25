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
| PB-045 | ActorDep on remaining tenant GETs + 401 siblings | In progress | Comments/alignment/reality/solutions/ontology graph/process-model/audit; connector preview 401; fetchGeneratedBpmn apiDownload |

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

1. **PB-045** — remaining tenant GET ActorDep (in progress).
2. **PB-001** — SF/Jira creds (ops only when accounts exist).

---

## Related

- [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md) — done items  
- [OPERATIONS.md](./OPERATIONS.md) — how to run / maintain  
- [SPECS.md](./SPECS.md) — architecture  
- [UserManual.md](./UserManual.md) — usage  
