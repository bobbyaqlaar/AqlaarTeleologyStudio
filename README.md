# Ontology-Teleology Studio (OTS)

Consultant workshop for one client engagement. It holds industry process and ontology baselines, records how that client actually works, and drafts gaps and initiatives that a person accepts before they count.

This page is the product as it runs on local `main` on 24 Nov 2026, plus the work still open in [docs/PRODUCT_BACKLOG.md](docs/PRODUCT_BACKLOG.md). If the two disagree, the backlog row is the status. GitHub has not run this `main`.

Deeper docs: [SPECS.md](docs/SPECS.md) · [UserManual.md](docs/UserManual.md) · [OPERATIONS.md](docs/OPERATIONS.md) · [PRODUCT_ARCHIVE.md](docs/PRODUCT_ARCHIVE.md).

---

## What is implemented

A consultant creates an engagement, picks an industry profile, and walks a fixed stepper. Stakeholders see only engagements they belong to. A draft from an agent stays a draft until a consultant accepts it. Accepting a draft does not make it an approved stream.

Shipped and in use:

- **Engagements** in Postgres, seeded from an industry profile (function units and value streams). A fresh database seeds Zenith Tech `eng-zenith-001` and Globex. An existing database is not rewritten: one seeded before 2026-12-27 holds the first sample as Acme Corp, `eng-acme-001`.
- **Membership.** The list and every engagement route allow a participant only. A missing engagement and a non-member both answer 404. The creator is stored as the first participant. A consultant on that engagement can add or replace a consultant or stakeholder, and cannot remove the last person.
- **Function-unit scope** from that participant record. The browser header `X-OTS-Function-Units` is ignored. There is no screen that edits the units. The participant API is the write. An engagement page loads the matching participant's units after paint, so the first paint is empty.
- **Industry baselines** under `data/baselines/{industry}/`: generic APQC, telecom, and 11 APQC industry PCFs. The industry-standards agent refreshes them from local reference files. It does not crawl the web.
- **All seven wizard steps**, below. The shell is the stepper and a footer. There is no sidebar.
- **Sign-off and handoff** at `/engagements/[id]/handoff`: the review queue, whether the work is signed off, a PDF document pack (who approved, the approved target state and gaps, the accepted initiatives) and a CSV of the initiatives. `/review` leads there.
- **Workshop, connectors, audit, and PDF export** are separate pages, not extra wizard steps.
- **SSO** through a dev Keycloak realm. Realm roles that count are administrator, then stakeholder, then consultant. A token with none of them is rejected. Audience defaults to `ots-web`. A realm imported before that audience mapper was added still issues `aud=account` until it is reimported.
- **Unsigned demo.** With auth optional or off, the header switches consultant and stakeholder only. It does not offer administrator. A missing role on that path is consultant.
- **Auth off** starts only when `ENVIRONMENT` is `dev`, `development`, `local`, `test`, or `testing`.
- **Template packs** can be imported and stored. They stay `draft`. Telecom's stream mapping is still marked agent-generated draft. Copying a pack into an engagement is refused until the pack is published, the licence check is recorded, and the mapping is not a draft. A pack that passes those three checks is still not copied. Engagements read `data/baselines`, not packs.
- **Deploy workflows** are skipped until `DEPLOY_PRODUCTION_ENABLED` or `DEPLOY_STAGING_ENABLED` is `true`. Switched on, they fail when `DEPLOY_COMMAND` is empty. They do not pretend to deploy.

`/health` is HTTP 200 and `status` `ok` only when Postgres and Fuseki both answered. Postgres down or not measured is HTTP 503. Fuseki down with Postgres up is `degraded`, not `ok`. The process can still start after a logged database failure. That log is not healthy. The meaning of each result is [OPERATIONS §2.5](docs/OPERATIONS.md). Startup still continues, which remains [PB-065](docs/PRODUCT_BACKLOG.md).

---

## Workshop

The stepper has seven steps, each with a page.

| Step | Page | Route |
|------|------|--------|
| 1 Scope & Directory | Which journeys and functions this client uses | `/engagements/[id]/streams` |
| 2 Current Flow | Process steps and the BPMN diagram | `/engagements/[id]/streams/[stream]/process` |
| 3 Data Model & Graph | Ontology graph and class editor | `/engagements/[id]/streams/[stream]/ontology` |
| 4 Target State | Goals, gaps, and ambitions | `/engagements/[id]/teleology` |
| 5 Gap Analysis | Current state against teleology | `/engagements/[id]/alignment` |
| 6 Initiatives | Cross-stream candidates a consultant can accept | `/engagements/[id]/initiatives` |
| 7 Sign-Off & Handoff | Approvals, then the document pack and the initiatives file | `/engagements/[id]/handoff` |

The engagement home is `/engagements/[id]`. Process and ontology follow the first loaded stream. If none is loaded, those steps return to Scope.

Other pages that exist:

| Page | Route | What it does now |
|------|--------|------------------|
| Engagement list | `/engagements` | Engagements this person belongs to |
| Reality | `/engagements/[id]/reality` | Current state beside objectives |
| Workshop | `/engagements/[id]/workshop` | Full-screen walkthrough. A session plan chooses the steps. |
| Connectors | `/engagements/[id]/connectors` | Salesforce and Jira preview and apply. Live credentials are operator setup ([PB-001](docs/PRODUCT_BACKLOG.md)). The first visit can fail and succeed on reload ([PB-076](docs/PRODUCT_BACKLOG.md)) |
| Audit | `/engagements/[id]/audit` | Stored audit events |
| Settings | `/engagements/[id]/settings` | Governance settings for this engagement |
| Actor–Method | `/engagements/[id]/streams/[stream]/process-model` | Typed steps behind the process page |

Generic streams are Order to Cash, Procure to Pay, Concept to Market, Hire to Retire, and Trouble to Resolve. A profile can enable a subset. The standard function units are Sales, Marketing, Customer care, Finance, Procurement, Production, Operations, Human Resources, Products, IT, and Networks. Custom function ids are allowed on a participant.

---

## Who can do what

| Person | What the app allows |
|--------|---------------------|
| Consultant | Edit the engagement, run drafts, accept an initiative, add a participant |
| Stakeholder | Approve in Sign-Off & Handoff, and edit only inside the function units on their participant row |
| Administrator | Named when the token carries that role. Does not gain consultant edit or stakeholder approve. A platform super-user is [PB-080](docs/PRODUCT_BACKLOG.md) and is not built |
| Anyone else | No access. A token with no OTS role is rejected. An outsider does not see the engagement |

Demo users in the dev realm are `alex` (consultant) and `jordan` (stakeholder). Passwords are in `infra/keycloak` and [OPERATIONS.md](docs/OPERATIONS.md). Neither user is an administrator.

---

## What is left

The groups below are the open work, against the original workshop: a person can run it on real baselines, and a draft is not an approval. PB-070 is archived. The backlog file has the current rows.

### The workshop is still false or blocked in these places

These are required for the workshop above to mean what it says.

- **PB-082.** The process a stakeholder reviews is still a linear activity list. Packs exist. Engagements do not clone them.
- **PB-063.** Workshop keyboard handling takes Space and arrows away from buttons and selects.
- **PB-076.** The connectors page can fail on the first load.
- **PB-083 and PB-096.** Connector apply can write raw sample values into the process. File evidence, for clients with no system API, is not built.
- **PB-092.** The ontology graph overlaps at template scale.
- **PB-052.** On a P2P page, the stepper and the footer still open O2C when O2C is the first loaded stream. The stream tabs follow the page. PB-053 and PB-071 were re-checked and do not do the old thing.

### Security and operations still open

- **PB-064.** Deleting an engagement logs a Fuseki failure and can leave seed and custom graphs behind.
- **PB-065.** Startup still serves after Postgres or Fuseki init fails. `/health` no longer calls that healthy. Empty production and staging deploys already fail closed, and auth off already refuses to start outside dev.
- **PB-081.** Not every governance action is in the audit trail. Some of those actions are not built yet.
- **PB-084.** Connector apply writes what the browser posts, and those routes are not limited to a consultant.
- **PB-098.** The API image does not contain everything the API imports, and a fresh database disagrees with the models on a few columns.
- **PB-104.** The governance CI steps no longer carry `continue-on-error` or `|| true`. The fairness eval still has its opt-in. Local knowledge-graph and rules checks still exit 1. GitHub has not run this `main`. The bypass sweep and the pre-commit and pre-push hooks stay a gap. The other slices are process work.
- **PB-106.** Several security settings can be set in both `.env` and `tenant.yaml`. `.env` wins.
- **PB-107.** A missing `tenant.id` warns and returns None. Name and owner already raise. None is not a successful empty tenant.

### Good to have, and explicitly later

The live path already has a review, comments, teleology text, a presenter, and Salesforce and Jira preview. These add to it:

- A second review gate, versioned approvals, contract records, a required rejection reason, and an administrator (**PB-054, PB-056, PB-059, PB-061, PB-080**). Inside PB-056, approval status still accepts any string.
- Structured corrections, provenance on each element, a prepared presenter, business language on stakeholder screens, objectives with measures, and a diagram-first process view (**PB-086 through PB-091, PB-093**). **PB-079** is the same jargon work as **PB-089**.
- An async review pack, which a September decision called v1 and which is not the live workshop (**PB-094**).
- ServiceNow and SAP, after the evidence contract (**PB-095**). A consultant review of the telecom draft mapping before that pack can be published (**PB-099**).
- Search on the engagement list (**PB-078**).
- Docs, test style, unused lock extras, agent evals, remaining dataclass models, and API-wide tracing (**PB-066, PB-067, PB-068, PB-069, PB-077, PB-097, PB-102, PB-103**). Live Salesforce and Jira credentials when those accounts exist (**PB-001**).
- Post-v1, and not this product: live crawl of standards bodies (**PB-040**), more frameworks (**PB-041**), unsupervised agents (**PB-042**), multi-tenant hosting (**PB-043**). This tree is one deployment per tenant.

---

## Run it

Full stack. `npm run dev` alone shows Couldn't load. Commands and the demo passwords are in [OPERATIONS.md](docs/OPERATIONS.md) §2–§3. From the repo root:

```bash
docker compose up -d postgres fuseki keycloak
```

Then the API (repo root) and the web app (`cd apps/web && npm install && npm run dev`).

| Service | URL |
|---------|-----|
| Web | http://localhost:3001 |
| API | http://localhost:8000 |
| Fuseki | http://localhost:3030 |
| Keycloak | http://localhost:8081 |

Postgres from Compose is on host port **5434**. A Postgres already listening on 5432 is a different server. Do not point the app at it.

```bash
curl -f -s http://localhost:8000/health
```

HTTP 200 is healthy only when the body says `"status":"ok"`. That is Postgres and Fuseki both answering. HTTP 503 is Postgres down or not measured. See [OPERATIONS §2.5](docs/OPERATIONS.md).

Tests, from [docs/review-levers.md](docs/review-levers.md):

```bash
cd apps/web && npm test
uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
```

A bare `pytest` at the repo root fails collection because `psycopg` is not on that path.

---

## Layout

```
apps/web/          Next.js 16. The wizard, workshop, and connectors
services/api/      FastAPI. Engagements, process, ontology, agents, connectors
services/ingest/   APQC and telecom baselines, and the industry-standards agent
services/templates/  Pack model, APQC import, and the clone refusal
data/baselines/    TTL and BPMN the running app reads
data/profiles/     Industry function units and streams
infra/keycloak/    Dev realm
docs/              Spec, manual, operations, backlog, archive
```

Reference baselines are regenerated with `uv run ots-industry-agent`. It will not overwrite a mapping file that a person has already reviewed. Detail: [services/ingest/industry_agent/README.md](services/ingest/industry_agent/README.md).

Engagement drafts (gap analysis, tags, ontology links, teleology, solution options, initiatives) go through `services/api`. OpenRouter is primary, Claude is the fallback, and gap analysis has a heuristic when no key is set. A failed draft is an error, not a saved acceptance.
