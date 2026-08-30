# Ontology-Teleology Studio (OTS)

Consultant platform for enterprise digital transformation: manage OWL ontologies, BPMN process maps, and teleology/goal alignment across value streams and enterprise function units.

---

## Vision

OTS holds industry-standard process and ontology baselines, supports enterprise customization through system integration and stakeholder workshops, and drives an iterative pipeline from current-state artefacts to AI initiative candidates aligned with organizational ambitions.

**Phase 2** adds autonomous agents that connect to enterprise systems to draft artefacts; workshops shift to verification-only sessions.

---

## Phase 1 — Current Build (v1)

**Status (2026-07-18):** Phase 1–2 shipped (alignment, agents, workshop, SSO, multi-industry profiles, actor–method process model). **Docs:** [SPECS.md](docs/SPECS.md) · [UserManual.md](docs/UserManual.md) · [OPERATIONS.md](docs/OPERATIONS.md) · [PRODUCT_BACKLOG.md](docs/PRODUCT_BACKLOG.md) · [PRODUCT_ARCHIVE.md](docs/PRODUCT_ARCHIVE.md).

Services are fetch-first against FastAPI/Postgres/Fuseki with in-memory mock fallback, so `npm run dev` alone still works for UI-only exploration.

### Streams vs processes

| | **Streams** (Step 1) | **Process** (Step 2) |
|---|---|---|
| **Level** | End-to-end value journey (O2C, P2P, C2M, H2R, T2R) | BPMN map inside a stream — tasks, approvals, handoffs |
| **Consultant** | Pick streams; **load generic baseline** | **Customize** flow; tag each step with a function unit |
| **Question answered** | *Which journeys matter for this client?* | *How does work actually happen?* |

**Streams = which journeys. Process = what happens inside each journey.** Load baselines first; customize in workshops second.

```
Engagement → Value stream (e.g. O2C) → Process (Steps + BPMN) + Ontology (OWL) + Teleology
```

### Consultant workflow (5 steps)

The app stepper follows this sequence. Consultants and function-scoped stakeholders co-edit; stakeholders also approve in Review.

| Step | Where in app | What you do |
|------|----------------|-------------|
| **0** | Engagements | Create engagement for client |
| **1 — Streams** | Value streams | Load baseline per O2C / P2P / C2M / H2R / T2R |
| **2 — Process** | Process | Steps (Actor–Method) default; BPMN tab for diagram edit + tags |
| **3 — Ontology** | Ontology (OWL) | Graph + class editor; link classes to process steps |
| **4 — Teleology** | Teleology | Capture goals, gaps, ambitions vs revenue / cost / CX / TTM |
| **5 — Review** | Review | Stakeholders approve; consultants resolve feedback |

**Phase 2 surfaces** (sidebar, after teleology):

| Surface | Route | What you do |
|---------|-------|-------------|
| **Reality ↔ Objectives** | `/engagements/[id]/reality` | Three-pane compare + **Ask** rail (rail/focus/discuss); jump to Workshop |
| **Alignment** | `/engagements/[id]/alignment` | Heatmap: current state vs teleology; run **Bridge gaps with AI** for stream-scoped solution options |
| **Initiatives** | `/engagements/[id]/initiatives` | Cross-stream transformation candidates (e.g. one initiative linking O2C + P2P + C2M) |
| **Workshop mode** | `/engagements/[id]/workshop` | Full-screen walkthrough with Ask rail, teleology chips, baseline-diff badges, scoped co-edit |

**Connectors** (optional): Salesforce / Jira import preview to pre-fill templates before or during workshops — see `/engagements/[id]/connectors`.

Detailed guides: [SPECS.md](docs/SPECS.md) · [Reality ↔ Objectives co-edit](docs/superpowers/specs/2026-07-18-reality-objectives-coedit-design.md) · [Hybrid Ask + P2](docs/superpowers/specs/2026-08-14-hybrid-ask-p2-design.md) · [Phase 1 streams vs processes](docs/superpowers/specs/2026-06-11-ots-phase1-design.md#2-streams-vs-processes)

### Roles

| Role | Permissions |
|------|-------------|
| Consultant | Edit BPMN (incl. full XML), OWL, teleology; load baselines; run agents/connectors; resolve comments; accept options/initiatives |
| Stakeholder | Co-edit in-scope artefacts (function/system tags, labels, OWL/teleology for assigned units or stream-level rows); comment; approve/reject in Review |

When you are not signed in (optional or off auth), the header **Role** radio switches consultant vs stakeholder (with function-unit scope). After SSO, the header shows your name and **Sign out** only. Bearer tokens go on API calls.

### Enterprise function units

Every BPMN step is tagged with one function:

Sales · Marketing · Customer care/experience · Finance · Procurement/SCM · Production · Operations · Human Resources · Products · IT · Networks

### Value streams (generic baseline)

Order to Cash (O2C) · Procure to Pay (P2P) · Concept to Market (C2M) · Hire to Retire (H2R) · Trouble to Resolve (T2R)

Vertical industry ontologies beyond the shipped telecom (TM Forum eTOM/SID) and
APQC industry PCFs — e.g. BIAN, Microsoft CDM — and **live** crawl of standards
bodies (vs local PDFs) are deferred to post-v1 (PB-040 / PB-041).

---

## UI build order

| Iter | Focus | Backend | Status |
|------|-------|---------|--------|
| A | Engagement shell, stream picker, baseline load | Mock | ✅ |
| B | BPMN editor, function tags, comments, AI gap drawer | Mock | ✅ |
| C | OWL graph viewer, class editor, BPMN links | **Fuseki + FastAPI** | ✅ |
| D | Teleology matrix + function drill-down | Mock | ✅ |
| E | Connectors + Review approval queue | Mock | ✅ |
| **F** | Alignment, gap-bridge + initiatives agents, Workshop mode, web SSO | **API + Fuseki + Postgres** | ✅ |

**After E (done):** Postgres core, live LLM gap analysis, ingestion agent, industry baselines, thesaurus mapping, system tagging + coverage matrix, Alembic, audit trail, PDF export, real connectors, Playwright E2E, API OIDC. **Iteration F (2026-07-11):** alignment report, solution options, initiative candidates, workshop presenter, web login.

### What ships in each iteration

| Iter | Routes / features |
|------|-------------------|
| **A** | App shell (dark/light, collapsible sidebar, stepper, breadcrumbs, role switcher), engagement CRUD, stream baseline load |
| **B** | `bpmn-js` editor, function tagging, stakeholder comment thread, debounced AI gap drawer, stream tabs |
| **C** | React Flow OWL graph (`subClassOf` + `precedes` edges), class tree/editor, BPMN link panel, Fuseki SPARQL |
| **D** | Teleology matrix table, row editor, org themes (revenue/cost/CX/TTM), function drill-down rows, submit/approve |
| **E** | Salesforce + Jira connector cards, field map, import preview/apply; Review queue (streams, teleology, BPMN feedback) |
| **F** | Alignment heatmap + current vs teleology; gap-bridge + initiative agents; Workshop mode; `ots:supportsGoal` links; OIDC web login |

### UX standards

Data-dense professional SaaS (Datadog/Palantir-inspired):

- **Dark default** + light toggle; enterprise **blue** accent on zinc surfaces
- **Geist Sans + Geist Mono**; balanced density; soft 8px radius cards
- Collapsible sidebar; icon + **Ontology-Teleology Studio** wordmark in header
- Horizontal **numbered stepper** (1–5); breadcrumbs; one primary CTA per screen
- **11 function-unit colors** with fixed legend on BPMN views
- Role-aware views; status badges (`Draft` · `In review` · `Approved` · `Rejected`)

Full spec: [`docs/superpowers/specs/2026-06-11-ots-phase1-design.md`](docs/superpowers/specs/2026-06-11-ots-phase1-design.md)

---

## Architecture

```
Next.js (apps/web)  →  FastAPI (services/api)  →  Fuseki (OWL/RDF)
        │                     │
        │                     └──  Postgres (engagements, streams, process
        │                          state, comments, teleology, solution_options,
        │                          initiatives, audit) + OpenRouter primary /
        │                          Claude fallback LLM (gaps, drafting agents)
        └── mock fallbacks for engagement/process/teleology when API offline;
            agents, alignment, connectors are API-only

services/ingest (uv)  →  ReferenceDocs (APQC xlsx/PDF, TM Forum MODA crawl)
                          → data/baselines/{industry}/{stream}.{ttl,bpmn}
                          → data/thesaurus/{apqc,etom,sid,alignments}.ttl
```

- **Frontend:** Next.js 16 App Router, React 19, TypeScript strict, Tailwind, shadcn/ui (base-ui), Geist fonts
- **OWL graph UI:** `@xyflow/react` + dagre layout for class nodes and relationship edges
- **API:** FastAPI sidecar for SPARQL, graph init, class CRUD, BPMN↔OWL links, alignment report, solution/initiative lifecycle
- **Semantic store:** Apache Jena Fuseki 5.1 (named graph per engagement stream)
- **Baselines:** `data/baselines/{industry}/{stream}.ttl` + `.bpmn` — generated by `uv run ots-ingest` / the [industry-standards agent](#agents) from APQC PCF v8 (generic + 11 industry PCFs) and TM Forum eTOM (telecom), with provenance, `ots:precedes` flow edges, and function-unit tags. **13 industries** shipped; kept current by the agent
- **Auth:** Keycloak dev realm + OIDC PKCE in web; API JWT verification; unsigned optional/off sessions use the header Role radio

### Fuseki named graphs

```
urn:ots:engagement:{engagementId}:stream:{streamType}
```

---

## Agents

OTS has two kinds of agent.

### Reference-data agent — keeping the business processes up to date

The **industry-standards agent** (`services/ingest/industry_agent`, CLI
`ots-industry-agent`) keeps the shared reference process baselines aligned with the
source APQC industry PCF standards. When a standards body publishes a new PCF version
(a refreshed PDF is added under `ReferenceDocs/Industries/`), the agent detects the
change and regenerates that industry's baselines. It is deterministic — no LLM needed.

```bash
uv run ots-industry-agent list                 # discovered industry PDFs
uv run ots-industry-agent check                # drift report; exits non-zero when a PCF changed
uv run ots-industry-agent sync --all           # re-emit changed industries (idempotent)
uv run ots-industry-agent sync --industry retail --force
```

Per industry it: parses the PDF → proposes a value-stream → PCF-subtree mapping
(draft `streams_{slug}.yaml`) → derives the engagement profile (`data/profiles/{slug}.json`)
→ emits OWL TTL + BPMN + SKOS thesaurus → validates. It never overwrites a human-reviewed
mapping (files without the `AGENT-GENERATED DRAFT` marker) and emits from the on-disk
YAML, so curated overrides win. A content-hash manifest (`data/baselines/.industry_manifest.json`)
makes `check`/`sync` idempotent, so it can **run periodically** (cron, CI open-PR-on-drift,
or a Claude Code routine) to track evolving standards. **13 industries** are kept in sync
today; generic (APQC) and telecom (eTOM) refresh through the same `ots-ingest` pipeline the
agent reuses. Details: [`services/ingest/industry_agent/README.md`](services/ingest/industry_agent/README.md).

### Engagement drafting agents (LLM)

In-app, LLM-backed agents draft engagement-specific artefacts for a consultant to verify
(`services/api/agents_router.py` + `gaps_router.py`, via `llm.py`): gap analysis, draft
process tags, draft ontology links, draft teleology, bridge-gaps solution options, and
cross-stream initiatives. OpenRouter primary, Claude fallback, heuristics for gap analysis
when no key is set. Every run is audit-logged (`agent.*` events). See [docs/SPECS.md §5](docs/SPECS.md).

---

## Repository layout

```
OTS/
├── apps/web/              # Next.js frontend
│   ├── app/engagements/   # Routes (streams, process, ontology, teleology, alignment, initiatives, workshop, connectors, review)
│   ├── app/auth/          # OIDC callback
│   ├── components/        # shell, bpmn, ontology, teleology, alignment, initiatives, workshop, connectors, review, …
│   └── lib/
│       ├── api/           # ontology, alignment, solutions, agent + trigger services → FastAPI
│       ├── auth/          # OIDC PKCE + session headers
│       └── mock/          # engagement, process, teleology, review stores (connectors API-only)
├── services/api/          # FastAPI + Fuseki client
├── data/baselines/        # Seed TTL per value stream (o2c, p2p, c2m, h2r, t2r)
├── docker-compose.yml     # Fuseki + API
└── docs/superpowers/specs/  # Design specs
```

---

## Getting started

### UI only (mock data, no Fuseki)

```bash
cd apps/web && npm install && npm run dev
```

Open [http://localhost:3001](http://localhost:3001) — redirects to `/engagements`.

### Full stack (ontology + Fuseki)

```bash
# Terminal 1 — semantic stack
docker compose up fuseki api

# Terminal 2 — UI
cd apps/web && npm run dev
# Optional: NEXT_PUBLIC_OTS_API_URL=http://localhost:8000
```

| Service | URL |
|---------|-----|
| Web | http://localhost:3001 |
| FastAPI | http://localhost:8000 |
| Fuseki | http://localhost:3030 |

### Demo engagement (Acme Corp)

Pre-seeded engagement `eng-acme-001` with O2C baseline loaded:

| Page | URL |
|------|-----|
| Dashboard | `/engagements/eng-acme-001` |
| Process (O2C) | `/engagements/eng-acme-001/streams/o2c/process` |
| Ontology (O2C) | `/engagements/eng-acme-001/streams/o2c/ontology` |
| Teleology | `/engagements/eng-acme-001/teleology` |
| Alignment | `/engagements/eng-acme-001/alignment` |
| Initiatives | `/engagements/eng-acme-001/initiatives` |
| Workshop | `/engagements/eng-acme-001/workshop` |
| Connectors | `/engagements/eng-acme-001/connectors` |
| Review | `/engagements/eng-acme-001/review` |

**Review demo seed:** O2C stream in review, finance teleology row in review, open BPMN feedback on credit check. Switch role to **Stakeholder** to approve scoped items; switch to **Consultant** to resolve feedback.

**Ontology note:** If a graph was loaded before edge support shipped, the API auto-reloads the baseline when classes exist but edges are empty. Force reload: `POST /api/v1/ontology/{engagementId}/{stream}/initialize?force=true`.

---

## Mock service layer

UI imports services, not fixtures directly. Swap to FastAPI/Postgres post-E without rewrites.

| Service | Location | Responsibility |
|---------|----------|----------------|
| `engagementService` | `lib/mock/services/engagement-service.ts` | CRUD engagements |
| `streamService` | `lib/mock/services/stream-service.ts` | Load baseline |
| `processService` / `commentService` / `aiGapService` | `lib/mock/services/process-service.ts` | BPMN, comments, gap analysis |
| `ontologyService` | `lib/api/ontology-service.ts` | Graph CRUD, goal links via FastAPI |
| `alignmentService` | `lib/api/alignment-service.ts` | Current vs teleology report (API-only) |
| `solutionsService` | `lib/api/solutions-service.ts` | Solution options + initiatives (API-only) |
| `agentService` | `lib/api/agent-service.ts` | Draft teleology, process tags, ontology links, bridge gaps, initiatives |
| `auditService` | `lib/api/audit-service.ts` | Audit event list + CSV export |
| `engagementExportService` | `lib/api/engagement-export-service.ts` | Watermarked PDF download |
| `teleologyService` | `lib/mock/services/teleology-service.ts` | Matrix, drill-down, approvals |
| `connectorService` | `lib/mock/services/connector-service.ts` | Connect, field map, preview, apply |
| `reviewService` | `lib/mock/services/review-service.ts` | Approval queue (+ accepted options/initiatives) |

---

## Documentation

| Document | Role |
|----------|------|
| [README.md](README.md) | **Introduction** — vision, workflow overview, quick start |
| [docs/SPECS.md](docs/SPECS.md) | **Formal specification** — architecture, layers, integration |
| [docs/UserManual.md](docs/UserManual.md) | **User manual** — day-to-day usage + command reference |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | **Operations** — provision → bootstrap → operate → maintain → verify → retire |
| [docs/PRODUCT_BACKLOG.md](docs/PRODUCT_BACKLOG.md) | **Open backlog** — remaining product items |
| [docs/PRODUCT_ARCHIVE.md](docs/PRODUCT_ARCHIVE.md) | **Archive** — completed backlog items |
| [docs/DemoScript.md](docs/DemoScript.md) | Demo recording script (E2E-validated) |
| [docs/manual-test-script.md](docs/manual-test-script.md) | Hands-on QA checklist |

**Backlog rule:** When an item is finished, move it from [PRODUCT_BACKLOG.md](docs/PRODUCT_BACKLOG.md) → [PRODUCT_ARCHIVE.md](docs/PRODUCT_ARCHIVE.md).

Open work and post-v1 ideas: [docs/PRODUCT_BACKLOG.md](docs/PRODUCT_BACKLOG.md). Session history: [docs/TODO-implementation-plan.md](docs/TODO-implementation-plan.md).
