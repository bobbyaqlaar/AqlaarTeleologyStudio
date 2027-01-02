# Ontology-Teleology Studio — Architecture Specification

**Version:** 2026-07-18 · **Repo:** [AqlaarTeleologyStudio](https://github.com/bobbyaqlaar/AqlaarTeleologyStudio)  
**Role:** Formal product/architecture specification (companion to [README.md](../README.md) introduction).

This document describes how OTS is structured across functional and non-functional layers, which components exist, and how they integrate to deliver consultant workshops, discovery analysis, and transformation design.

---

## 1. Purpose and scope

OTS is a consultant platform for enterprise digital transformation. It holds industry-standard **process** (BPMN), **ontology** (OWL), and **teleology** (goals/gaps/ambitions) baselines; captures client-specific customizations through workshops and system connectors; and uses **drafting agents** to propose artefacts that humans verify before acceptance.

**In scope (shipped):**

- Value streams per engagement, seeded from the industry profile (default O2C, P2P, C2M, H2R, T2R)
- **13 industry baselines**: generic (APQC cross-industry PCF), telecom (TM Forum eTOM), and 11 APQC industry PCFs (retail, utilities, consumer products/electronics, up/downstream petroleum, education, healthcare provider, health insurance payor, life sciences, property & casualty insurance)
- **Per-engagement configuration** from industry profiles: the industry-appropriate function-unit subset + value streams (`data/profiles/*.json`)
- **Actor–Method process model** (optional per stream): steps as typed method invocations owned by actors, dataflow-validated against ontology types, BPMN generated from the steps
- Postgres persistence, Fuseki semantic store, OpenRouter-primary LLM agents
- **Industry-standards agent** that keeps the reference baselines in sync with the source PCF standards (see §5.1)
- Alignment scoring, gap-bridge options, cross-stream initiatives, workshop presenter
- **Reality ↔ Objectives** compare workspace + function-scoped co-edit (consultant + stakeholder)
- **Hybrid Ask** (rail / focus / discuss) on Reality and Workshop for show-and-tell interviews
- Audit trail, PDF export, OIDC SSO (Keycloak dev realm)

**Out of scope (post-v1):** autonomous unsupervised agents, live web crawl of standards bodies (the industry-standards agent syncs from locally-held PCF PDFs), SHACL enforcement in production, hand-authored vertical ontologies beyond the seeded frameworks.
Note: PB-030 implemented ingest SHACL + class-field runtime gate; Fuseki-native SHACL still planned post-v1.

---

## 2. Layered architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│  PRESENTATION — Next.js 16 (apps/web)                                   │
│  App Router · React 19 · bpmn-js · React Flow · shadcn/base-ui          │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS / fetch (Bearer + demo headers)
┌───────────────────────────────▼─────────────────────────────────────────┐
│  APPLICATION — FastAPI (services/api)                                     │
│  Routers: engagements, process, ontology, teleology, gaps, agents,      │
│           alignment, solutions, connectors, audit, export               │
│  Cross-cutting: auth (OIDC JWT), audit writer, llm.py                   │
└───────┬─────────────────────┬──────────────────────┬────────────────────┘
        │                     │                      │
        ▼                     ▼                      ▼
┌───────────────┐   ┌─────────────────┐   ┌─────────────────────────────┐
│  Postgres     │   │  Apache Fuseki  │   │  LLM providers              │
│  relational   │   │  OWL/RDF graphs │   │  OpenRouter (primary)       │
│  state        │   │  + SKOS thesaurus│   │  Anthropic Claude (fallback)│
└───────────────┘   └─────────────────┘   │  ollama, stub: TESTS ONLY,  │
        ▲                     ▲           │  NO fallback (PB-124, 129)  │
        │                     │           └─────────────────────────────┘
        ▲                     ▲
        │                     │
┌───────┴─────────────────────┴───────────────────────────────────────────┐
│  INGESTION — services/ingest (uv CLI: ots-ingest)                       │
│  APQC xlsx/PDF · TM Forum MODA → TTL + BPMN + SKOS thesaurus            │
└─────────────────────────────────────────────────────────────────────────┘
        ▲
┌───────┴───────────────────────────────────────────────────────────────────┐
│  REFERENCE DATA — ReferenceDocs/, data/baselines/, data/thesaurus/       │
└───────────────────────────────────────────────────────────────────────────┘
```

### 2.1 Functional layers

| Layer | Responsibility | Primary artefacts |
|-------|----------------|-------------------|
| **Engagement** | Client project shell, progress, participants | `engagements`, `value_streams` |
| **Streams** | Which journeys apply; baseline load per stream | Baseline TTL/BPMN from `data/baselines/{industry}/` |
| **Process** | BPMN customization, function tags, the applications a step runs on | `process_states.bpmn_xml`, `element_meta` |
| **Ontology** | OWL graph per stream, adding, editing and removing business concepts, BPMN links, thesaurus map, seed promote | Fuseki stream graph + `urn:ots:engagement:{id}:seeds` |
| **Teleology** | The client's purpose; goals, gaps and ambitions per process and function, and what each does for the seven business values | `client_purposes`, `teleology_rows` |
| **Discovery** | Current vs desired alignment, evidence join | `GET /alignment/{eng}` |
| **Solutions** | Stream-scoped options + cross-stream initiatives | `solution_options`, `initiatives` |
| **Workshop** | Same-screen presenter over process → ontology → teleology | Reads process + Fuseki + teleology live |
| **Connectors** | Salesforce/Jira preview → pre-fill process meta | `connector_*` tables |
| **Governance** | Review queue, audit, PDF export | `audit_events`, reportlab PDF |

### 2.2 Non-functional layers

| Concern | Implementation |
|---------|----------------|
| **Persistence** | Postgres 17 (Alembic migrations); Fuseki 5.1 named graphs |
| **Availability** | Fetch-first web services. Named load **and** leftover writes throw on failed HTTP. The UI shows Sign in / Couldn't load / a write error — never sample records or a fake save. |
| **Security** | OIDC PKCE (web) + RS256 JWT verification (API); `OTS_AUTH_MODE` off/optional/required |
| **Observability** | Append-only `audit_events` on every mutation; CSV export |
| **AI resilience** | `llm.py`: OpenRouter first, Claude fallback; heuristics for gap analysis and initiative draft. Other drafting endpoints return an error when the LLM is down. With `OTS_LLM_PROVIDER=ollama` a local model answers and there is **no fallback** — a test run cannot reach a hosted, closed-weights model (PB-124). `stub` (fixed answers, the e2e suite) has none either and is refused outside a dev profile; any other value stops the API from starting (PB-129) |
| **Tenant identity** | `.agenticframework/tenant.yaml` only: `tenant.id`, `tenant.name`, `tenant.owner`. A missing name or owner raises. `TENANT_ID` and `AGENT_OWNER_ID` are not read. `ENVIRONMENT` stays in `.env` |
| **Multi-tenancy** | One GitHub project per tenant. Engagement-scoped rows and Fuseki graph URIs inside that deployment |
| **UX** | Dark default + light; visual tokens in `apps/web/app/globals.css` `/* === GUI knobs`; named states in `NamedStateFrame` (`data-slot="named-state"`); page title `font-heading` on `AppHeader`; wordmark `data-slot="wordmark"`; dense tables; role-aware edit vs approve; guided stepper; unsigned role radio unlabeled Dev; SSO header name + sign out; Process/Ontology hrefs from first loaded baseline on `get()`; failed list/get/progress/comments and leftover writes throw so Couldn't load or a write banner can fire |

---

## 3. Component map

### 3.1 Frontend (`apps/web`)

| Area | Route | Key components | Backend dependency |
|------|-------|----------------|-------------------|
| Shell | All except workshop | `app-shell`, `wizard-footer`, `engagement-stepper`. No sidebar. Seven steps: Scope, Current Flow, Data Model, Target State, Gap Analysis, Initiatives, Sign-Off & Handoff. | `engagements/progress` |
| Scope | `/engagements/[id]` | scope directory workspace | `engagements`, profiles |
| Process | `…/streams/[stream]/process` | `process-unified-workspace` (Steps default + BPMN tab), `process-model-workspace`, `bpmn-editor`, `function-tag-panel` | `process`, `process-model`, `gaps` |
| Ontology | `…/streams/[stream]/ontology` | `owl-graph-viewer`, `add-concept-panel`, `owl-class-panel`, `thesaurus-panel`, `ai-link-suggestions-panel` | `ontology` (Fuseki) |
| Teleology | `/engagements/[id]/teleology` | `client-purpose-section`, `client-purpose-dialog`; `teleology-workspace`, matrix + drill-down | `verdicts`, `teleology` |
| Reality | `/engagements/[id]/reality` | `reality-workspace` three-pane compare | `reality`, `alignment` |
| Alignment | `/engagements/[id]/alignment` | `alignment-heatmap`, `solution-option-card` | `alignment`, `agents/bridge-gaps` |
| Initiatives | `/engagements/[id]/initiatives` | `initiative-card`, `initiative-form`, `initiative-applications`, `initiative-linkage` | `agents/draft-initiatives`, `solutions`, `inventory` |
| Workshop | `/engagements/[id]/workshop` | `workshop-workspace`, slides, parking lot | process + ontology + teleology + alignment |
| People | `/engagements/[id]/people` | `people-workspace`, `person-dialog`, `remove-person-dialog` | `engagements/{id}/participants`, `engagements/{id}/people` |
| Applications, Platforms | `/engagements/[id]/applications`, `/engagements/[id]/platforms` | `inventory-workspace`, `inventory-dialog`, with the list as a parameter; on steps: `application-picker` | `inventory` |
| Connectors | `/engagements/[id]/connectors` | `connectors-workspace` | `connectors` (API-only) |
| Sign-Off & Handoff | `/engagements/[id]/handoff` (`/review` redirects) | `review-queue-table`, `handoff-card` | teleology + streams + comments + `handoff_router` |
| Audit | `/engagements/[id]/audit` | `audit-trail-workspace` | `audit` |
| Auth | `/auth/callback` | OIDC completion | `/api/auth/token` → Keycloak |

**Service boundary:** `lib/api/*` talks to FastAPI (no mock). `lib/services/*` and engagement config **update** call `apiFetch` only — leftover writes (create/delete, load baseline, process save/comments, teleology row mutations) throw on 401/403 and on 5xx / unreachable. Do not return in-memory sample records. Concept picker uses nested Sign in / Couldn't load (`AuthRequiredState` / `LoadFailedState`). Production UI does not call `tolerateNonAuth` (helper stays in `workspace-load.ts` for tests). Engagement **list/get/getProgress**, teleology **getMatrix**, process **load**, and **comment list/listOpen** throw on 5xx so the UI can show Couldn't load instead of sample records. Process/Ontology hrefs use the first loaded baseline from `engagement.get()`, not a silent O2C guess. RSC sends Bearer from httpOnly `ots_access_token`; logged-out **client** still sends demo `X-OTS-User-*` for optional mode. Refresh uses httpOnly `ots_refresh_token`; `POST /api/auth/refresh` + middleware keep RSC Bearer until Keycloak SSO ends. Failed refresh clears token cookies. `OTS_AUTH_MODE=required` gates ActorDep tenant reads and writes (public catalogs: profiles, ontology baselines/thesaurus). Connector preview/apply rethrow 401/403. Generated BPMN uses `apiDownload`. Engagement list and client workspaces split **auth / error / empty / ready** (401 is sign-in, not an empty list). Playwright `sso-required` fails closed if Keycloak is down.

### 3.2 API (`services/api`)

| Router | Prefix | Integrates with |
|--------|--------|-----------------|
| `engagements_router` | `/api/v1/engagements` | Postgres; per-engagement config from `profiles.py`; triggers Fuseki init on baseline load. `…/{id}/participants` adds, changes and removes people under a row lock and never leaves an engagement without a consultant; `…/{id}/people` finds those who signed in within 12 months. `…/{id}/packs` lists, clones and removes template packs (§3.4) |
| `profiles_router` | `/api/v1/profiles` | Industry profiles (function units + value streams) from `data/profiles/*.json` |
| `process_router` | `/api/v1/process` | Postgres BPMN + element meta |
| `process_model_router` | `/api/v1/process-model` | Actor–method model: actors, methods, typed params, steps, globals, dataflow validation; generated BPMN written to `process_states`; `seed-from-process` re-seeds Steps from stored BPMN; writes to the steps of one engagement take turns; the id of another engagement's row answers like an unknown id |
| `inventory_router` | `/api/v1/inventory` | Postgres `applications` and `platforms`; every member reads, consultants add, edit and remove; also sends the vendor suggestions a client does not have yet |
| `ontology_router` | `/api/v1/ontology` | Fuseki SPARQL; baseline TTL from disk; `POST` / `PATCH …/classes` add and edit a business concept, `POST …/classes/remove` removes one |
| `teleology_router` | `/api/v1/teleology` | Postgres matrix |
| `verdicts_router` | `/api/v1/verdicts` | Postgres `client_purposes`: `GET` and `PUT …/{id}/purpose`. Every member reads, consultants write; `null` when nobody has written it |
| `comments_router` | `/api/v1/comments` | Postgres threads |
| `gaps_router` | `/api/v1/gaps` | Postgres process + Fuseki labels + `llm.py` |
| `agents_router` | `/api/v1/agents` | Postgres + Fuseki context + `llm.py` |
| `alignment_router` | `/api/v1/alignment` | Postgres teleology/process + Fuseki mappings + goal links |
| `reality_router` | `/api/v1/reality` | Baseline disk + process + Fuseki + teleology + alignment slice |
| `solutions_router` | `/api/v1/solutions` | `solution_options` lifecycle; `initiatives` create, edit (drafts only, stale write 409) and lifecycle |
| `connectors_router` | `/api/v1/connectors` | Postgres + live Jira/Salesforce HTTP |
| `audit` | `/api/v1/audit` | Read-only audit log |
| `export_router` | `/api/v1/engagements/.../export.pdf` | Postgres snapshot + reportlab |
| `handoff_router` | `…/engagements/{id}/handoff.pdf`, `…/initiatives.csv` | What is approved or accepted, and who approved it (from `audit_events`); signed off is `stream_scope.loaded_in_scope`, all approved, as in `progress` |

### 3.3 Ingestion (`services/ingest`)

Deterministic pipeline from `ReferenceDocs/` to emitted artefacts:

```
parse-apqc / parse-moda / parse-industry
        → cache (JSONL)
        → emit --industry <slug> --stream o2c|…|all
        → data/baselines/{industry}/{stream}.{ttl,bpmn}
        → data/thesaurus/{apqc,apqc_{industry},etom,sid}.ttl
        → validate (acyclic precedes, labels, function units)
        → optional `ots-ingest thesaurus-dedup` collapses same-parent eTOM/SID duplicate concepts; `skos.emit` skips reintroduction on re-emit
```

Human-editable maps: `mapping/streams.yaml`, `mapping/streams_{industry}.yaml`,
`mapping/alignments/apqc-etom.yaml`. `emit --industry <slug>` loads that industry's
own PCF cache (`cache/apqc_{slug}.jsonl`) and its `streams_{slug}.yaml` (prefixes
pinned to that industry's numbering), and also emits a per-industry SKOS thesaurus.

**Industry-standards agent** (`services/ingest/industry_agent`, CLI `ots-industry-agent`)
wraps this pipeline to keep the reference baselines current — see §5.1.

### 3.4 Template component model (`services/templates`) — cloned through the API, not yet read by a screen

Template packs are typed components stored in Postgres: capabilities, activities, roles, systems, entity types, KPIs and goals, plus attributes, edges and axioms. Every component is an instance of an OTTR pattern from the single catalog `services/templates/patterns/ots.stottr`. The projector expands a pack to RDF/OWL with maplib and checks the result with SHACL (`patterns/shapes.ttl`), naming the offending element ids on failure. OWL the tables don't model is stored as axioms, either as OTTR axiom-pattern instances or as opaque Turtle with `{{ref:<id>}}` placeholders. Component IRIs are `http://ots.local/c/<id>`.

| Piece | Role |
|-------|------|
| `catalog.py`, `patterns/ots.stottr`, `metamodel.ttl`, `shapes.ttl` | Pattern catalog, `otsm:` vocabulary, projection shapes |
| `validate.py` | `validate_pack` — the one structural verdict (store, projector, CLI) |
| `projector.py` | Pack → RDF graph (maplib) → SHACL |
| `services/api/template_store.py` | The only writer of `template_*` tables (validated, versioned, audited) |
| `publish_gate.py` | `publish_refusals`: why a pack may not be cloned (draft, licence not verified, draft stream mapping) |
| `clone.py`, `services/api/engagement_pack_store.py` | A pack copied into an engagement; the only writer of `engagement_*` pack tables |
| `ots-templates` CLI | `validate`, `project` (file or `--pack`), `load` |

**Cloning with lineage (S7, first part; PB-140).** A clone is a copy, not a reference: the template can change afterwards and the clone does not.

- An element's id is `<engagement id>.<template id>`; `derived_from` holds the template's id. The pack row holds the template version, licence, attribution, and who cloned it and when.
- The packs it depends on are copied with it, in one transaction. One that is already there at the same version is used as it is.
- 409 lists every reason: the gate's three, for the pack and for each dependency; already cloned (same or newer version); a dependency cloned at another version. Nothing is written.
- The clone has its own tables. Processes, the data model, goals and approvals are not touched, and no screen reads the clone yet (PB-167).
- A cloned pack can be removed unless another cloned pack depends on it.

**S2 (APQC capability maps):**
- `ots-templates import-apqc` re-parses `ReferenceDocs` (no ingest cache) into packs `apqc-{slug}`:
  - generic + 11 industry PCFs + the APQC Telecom PCF;
  - levels 1–3 become Capability, levels 4–5 Activity;
  - `PartOf` hierarchy with no fake flow, plus `ValueStream` nodes and `Includes` scope edges carrying the stream's default function unit.
- `ots-templates verify-baselines` proves every stream of generic + 11 industries equals its committed `data/baselines` TTL. Telecom is reported not comparable, since its baselines are eTOM.
- `services/templates/scope.py` is the one stream-scope resolver.
- The telecom stream mapping (`services/ingest/mapping/streams_telecom_pcf.yaml`) is an agent draft awaiting consultant review.

**Conformance (2026-09-15):**
- Template model data types are Pydantic V2 models.
- Every template step emits an OpenTelemetry span `agent.template.<step>` through the vendored `runtime/tracing.py`: `cli.<command>`, `project`, `import_apqc`, `verify_baselines`, `save_pack`, `delete_component`.
  - Span attributes: `tenant.id`, `agent.role`, `agent.name=ots-templates`, plus ids and counts only.
  - Resource: `project.name`, `environment`, `agent.owner_id` (from `.agenticframework/tenant.yaml`).
- Export goes to `OTEL_EXPORTER_OTLP_ENDPOINT`; the CLI prints whether spans are exported.
- `llm.model_name` is not stamped: these paths call no LLM.

Not yet: MIT pattern packs (S3), entity/KPI/flow packs (S4–S6), screens, Fuseki and BPMN from cloned packs (PB-167), moving existing engagements over (PB-168), comparing a clone with a newer pack (PB-169), UI (S8) — see `docs/superpowers/specs/2026-09-15-template-component-model-design.md`.

### 3.5 Infrastructure (`docker-compose.yml`, `infra/`)

| Service | Port | Role |
|---------|------|------|
| `postgres` | 5434→5432 | Engagement and artefact state |
| `fuseki` | 3030 | OWL/RDF + SPARQL |
| `keycloak` | 8081 | Dev OIDC IdP (`infra/keycloak/ots-realm.json`) |
| `api` | 8000 | Optional containerized FastAPI |

Host Postgres publishes **`5434`**. If another local stack already binds that port, see [OPERATIONS §2.4](./OPERATIONS.md) (diagnose / remap; volumes stay per Compose project).

---

## 4. Data model integration

### 4.1 Postgres (relational truth)

| Table | Written by | Read by |
|-------|------------|---------|
| `engagements` / `value_streams` | Engagement create, baseline load, approval | Stepper, review, workshop |
| `people` | Opening the engagement list or an engagement | People screen (who can be added) |
| `process_states` | First visit to a process, BPMN save, element tag, connector apply, AI tag accept | Process UI, gaps, agents, alignment |
| `applications` | Applications screen, tagging a step, the initiative form, the migration that made the table | Applications screen, every reader of step tags (`inventory_store.with_names`), initiatives and both handoff files (`inventory_store.names`) |
| `platforms` | Platforms screen | Platforms screen, Applications screen |
| `client_purposes` | *Edit purpose* on Target State | Target State |
| `teleology_rows` | First visit to the goals, consultant edit, agent draft, option accept | Teleology, alignment, review |
| `process_comments` | Workshop parking lot, process comments | Review queue |
| `solution_options` / `initiatives` | Bridge-gaps / draft-initiatives agents; initiatives also by hand (`edited_by_person`) | Alignment, initiatives, review |
| `connector_*` | Connect, mapping PATCH, apply | Connectors workspace |
| `audit_events` | All mutating routers | Audit UI, compliance export |
| `template_packs`, `template_pack_dependencies`, `template_components`, `template_attributes`, `template_edges`, `template_axioms`, `template_axiom_refs` | `template_store.save_pack` / `delete_component` (via `ots-templates load`) | `ots-templates project --pack`; `engagement_pack_store.clone_pack` |
| `engagement_packs`, `engagement_components`, `engagement_attributes`, `engagement_edges`, `engagement_axioms` | `engagement_pack_store.clone_pack` / `remove_pack` | `GET …/{id}/packs` and `…/packs/{pack_id}`; no screen yet (PB-167) |

**People (PB-139).** `people` holds everyone who has opened the engagement list or an engagement they are on: id, name, username, sign-in role, last seen. The picker leaves out anyone not seen for 12 months (`engagements_router.PICKER_WINDOW`, PB-160) until they are seen again; the row stays, and nothing else reads that date. An engagement's participant records are in its own row and bind to that id. On an engagement the lower of the sign-in role and the recorded role applies (`membership.engagement_role`; `lib/auth/engagement-role.ts` mirrors it for the screen).

**Applications and platforms (PB-108).** `applications` holds what one client runs: name, owner (a function of the directory, a contact, or both), bought or built, and the day it came into use, which can be marked approximate. An empty column means *not known*. `element_meta[step].systems` holds ids of this table. A vendor from `services/api/system_catalog.py`, the only vendor list, keeps the vendor's id and joins the table when it is first put on a step; one that a person types gets `app-<random>`. Names are unique in an engagement, ignoring case. A stakeholder can add one only while tagging a step they may edit (`newApplication`). An application that a step on a map names cannot be removed: 409 lists the steps. Every writer of `element_meta` takes `process_router.locked_state` first; a removal locks only the application. Readers show names, never ids. A tag left on a step that was deleted and brought back reads "Removed application".

`initiatives.applications` is a list of `{applicationId, effect, note}`: what the initiative `replaces` or `changes`, and which features when it is not all of it. An application is in it once. Only people write it, in the create and edit routes; a model's draft never does. The ids go through the same check and share lock as a step's (`inventory_store.named_ids`). Replies add the name it has now. An application that an initiative names, whatever its status, cannot be removed.

`platforms` is a second list with the same columns, rules and routes; only consultants add to it, and nothing is suggested, so every id is `plat-<random>`. `applications.platform_ids` holds what an application runs on, sorted, each once; empty means *not known*. Saving it takes a share lock on each platform (`inventory_store.platform_ids`), and a removal locks the platform before it looks for uses, so a platform that an application runs on cannot be removed: 409 lists the applications. One product can be in both lists, as two entries. Steps and initiatives name applications only. Platforms are in no exported file and no AI prompt.

**Business values (PB-109).** What a goal, the purpose or an initiative can serve. `services/api/org_themes.py` is the one list: Revenue (`revenue`), Cost (`cost`), Customer experience (`cx`), Time to market (`ttm`), and three under the word *Internal*: Internal - Experience (`ix`, the client's own people and their systems, not their customers), Enterprise risk management (`risk`) and Brand enhancement (`brand`). The request types, the AI answers' shape, the prompts and the labels in both handoff files come from it; `lib/constants/org-themes.ts` adds the colours, and `org-themes.test.ts` parses the Python list and fails when the two differ. A value that a stored goal or initiative does not hold reads as nothing stated, so none was changed when the list grew from four to seven. A value that a model makes up is dropped. An initiative that names none reads *No business value named* on its card and form; it can be saved and accepted.

`client_purposes` holds at most one row for an engagement: `statement`, the values something was said about, and who wrote it last and when. No row means *nobody has written it*. The statement is one paragraph, each value has at most 20 sentences, and each text at most 500 characters. A save sends the `updatedAt` it opened, or `null` when there was none, and gets 409 when it is no longer that one. It can be rewritten, not emptied. A change writes `purpose.edited` to the audit trail with the names of the fields, not their text; saving the same again writes nothing. It needs no approval, and it is in no exported file and no AI prompt yet.

### 4.2 Fuseki (semantic truth)

**Per engagement stream:**

```
urn:ots:engagement:{engagementId}:stream:{streamType}
```

Triples include: `rdfs:label`, `ots:functionUnit`, `ots:precedes`, `ots:linkedBpmnElement`, `ots:mapsToConcept`, `ots:supportsGoal`, `owl:equivalentClass` (to engagement seeds).

**Business concepts (plan S16).** `POST …/classes` (consultants) and `PATCH …/classes` check the concept with the ingest SHACL shapes, which for one request also accept the functions in the engagement's directory: 422 with the violations. The server makes the URI, `ots:Concept_<uuid>`. A name is unique, ignoring case, across the engagement's loaded or custom, switched-on processes. The check is a `FILTER NOT EXISTS` inside the write, so two people cannot both add it: 409 names the process. When Fuseki does not answer, every ontology route is 503.

**Storage (PB-155).** The dataset `ots-tdb2` is TDB2, on Fuseki's volume. A process's template is copied in when it is first opened and never replaced on its own. A thesaurus graph carries its file's SHA-256 (`ots:sourceSha256`) and is loaded again when the file differs. Subtype checks read the engagement's own graphs and the thesauri. At startup the API clears graphs of engagements whose deletion is audited and whose row is gone.

**Removing one (PB-156).** `POST …/classes/remove` (consultants) answers 204, or 409 with the list while anything links to the concept: any triple about it other than its type, name and owner, any triple that names it, and in Postgres `process_globals`, `method_params` and `connector_field_mappings`. A step or goal link whose target is gone does not count. Only concepts whose URI starts with `ots:Concept_` can be removed; only `POST …/classes` makes those, and the API says so as `addedByConsultant`. The delete repeats the check, and the routes that add a link write nothing when the concept is gone. Postgres and Fuseki share no transaction, so a variable or connector field typed during a removal can keep the old URI.

**Engagement seeds (promoted Schema.org / Dublin Core types, and eTOM concepts for aligned APQC ones):**

```
urn:ots:engagement:{engagementId}:seeds
```

Consultants **Promote** a mapped thesaurus concept into this graph; stream classes link via `owl:equivalentClass`. Baseline stream reload does not clear the seeds graph.

The seed is the concept's `skos:exactMatch`: in its own thesaurus for `schema` and `dc`, in `alignments.ttl` for the 30 APQC concepts with a reviewed eTOM link (PB-126). Each class carries `promotableConcepts`, the mapped concepts that have one; `null` means it could not be read.

**Thesaurus (shared, lazy-loaded):**

```
urn:ots:thesaurus:apqc | etom | sid | schema | dc
```

Initialized from `data/thesaurus/*.ttl` on first search or mapping (`schema.ttl`, `dc.ttl` are curated workshop seeds).

### 4.3 Cross-store joins (alignment report)

`GET /api/v1/alignment/{eng}` deterministically scores each function unit 0–100 by joining:

- Teleology ambitions/goals (Postgres)
- Tagged steps and their applications (Postgres `element_meta`)
- Ontology class labels and thesaurus mappings (Fuseki)
- Goal traceability links `ots:supportsGoal` (Fuseki)

Agents and workshop wrap-up consume the same report.

---

## 5. Agents

OTS has two classes of agent:

- **§5.1 Reference-data agents** — offline/batch jobs that keep the *shared* reference
  business-process baselines current with the source standards. Deterministic (no LLM
  required); run on a schedule or in CI.
- **§5.2 Engagement drafting agents** — LLM-backed endpoints that draft *engagement-specific*
  artefacts for a consultant to verify. Triggered in-app.

### 5.1 Reference-data agent — keeping business processes current

The **industry-standards agent** (`services/ingest/industry_agent`, CLI
`ots-industry-agent`, see `services/ingest/industry_agent/README.md`) keeps the
per-industry baselines in `data/baselines/{industry}/` aligned with their APQC
industry PCF source documents in `ReferenceDocs/Industries/`. When a standards body
publishes a new PCF version (a refreshed PDF dropped into `ReferenceDocs/`), the agent
detects the change and regenerates that industry's process baselines.

**Pipeline per industry:** parse PDF → `ProcessElement` cache → propose a value-stream →
PCF-subtree mapping (keyword heuristics over the industry's own level-1/2 categories → a
*draft* `streams_{slug}.yaml`; optional `--llm-refine` via shared `llm.py`) → derive the engagement profile (`data/profiles/{slug}.json`:
function-unit subset + value streams) → emit OWL TTL + BPMN + SKOS thesaurus → validate.

| Aspect | Behaviour |
|--------|-----------|
| **Commands** | `ots-industry-agent list \| check \| sync [--industry \| --all] [--force] [--llm-refine]` · `check-seeds` · `sync-seeds [--force]` |
| **Drift detection** | `check` compares each source PDF's content hash against `data/baselines/.industry_manifest.json`; exits non-zero when any industry is new/changed (so a scheduler can gate a sync) |
| **Idempotency** | `sync` skips industries whose PDF hash is unchanged and whose outputs exist, unless `--force` |
| **Human-curated overrides** | never overwrites a `streams_{slug}.yaml` lacking the `AGENT-GENERATED DRAFT` marker, nor an existing profile; emits from the on-disk YAML so curated mappings win |
| **Seed vocab refresh** | `sync-seeds` refreshes allowlisted `schema.ttl` / `dc.ttl` from Schema.org + DCMI dumps; manifest `data/thesaurus/.seed_manifest.json` |
| **Periodic operation** | cron / CI (open-PR-on-drift) / a Claude Code routine — all keyed off the `check` exit code (README documents each) |
| **Output** | 13 industries currently kept in sync; every baseline validates, every BPMN parses clean |
| **Reviewability** | industry `streams_*.yaml` are **curated** (no `AGENT-GENERATED DRAFT` marker); agent only writes that marker on *new* industries. `telecom` (eTOM) and `NACE` are excluded |

The generic (APQC cross-industry) and telecom (TM Forum eTOM) baselines are refreshed
through the same `services/ingest` pipeline (`ots-ingest emit`) whose parsers the agent
reuses, so all reference data flows through one deterministic, validated path.

### 5.2 Engagement drafting agents (LLM)

All drafting agents share `services/api/llm.py`:

1. **Primary:** OpenRouter (`OPENROUTER_API_KEY`, model `OTS_LLM_MODEL` default `openrouter/auto`)
2. **Fallback:** Anthropic Claude (`ANTHROPIC_API_KEY`, `OTS_LLM_FALLBACK_MODEL`)
3. **Failure:** `LlmUnavailable` — gap analysis and initiative draft degrade to heuristics; other drafting endpoints return an error to the UI

**Tests take two more paths, and only tests (PB-124, PB-129).** With
`OTS_LLM_PROVIDER=ollama`, `generate_json` calls a local daemon
(`services.ollama.url` in `apps/web/config/endpoints.json`, model
`OTS_OLLAMA_MODEL`, default `qwen3:4b`) and **returns no fallback**: a local
failure raises `LlmUnavailable`, so a run cannot quietly bill a hosted model.
It is set in `services/api/tests/conftest.py` and the CI pytest step. With
`OTS_LLM_PROVIDER=stub`, `services/api/llm_stub.py` answers with no model and no
fallback: it reads the ids in each agent's own prompt and returns deterministic
text that starts with `[stub]`. Both API `webServer` entries of
`apps/web/playwright.config.ts` set it. The API refuses to start with it unless
`ENVIRONMENT` is a named dev profile, the list that also guards
`OTS_AUTH_MODE=off`. Unset, the chain above is untouched; any other value is
refused at startup. The real ollama path is covered by one opt-in test,
`services/api/tests/test_llm_live_ollama.py` (`OTS_LIVE_OLLAMA=1`), which says
`NOT RUN` in the summary when it did not run. The local model **succeeds
slowly** (`draft-initiatives` measured **206.2s** on 2026-12-12), which is why
the e2e journey no longer waits on it: the slowest AI step on the stub measured
**2.53s** on 2026-12-25. Every wait is named and derived in
`apps/web/lib/testing/budgets.ts` (PB-128).

| Agent | Trigger | Endpoint | Output |
|-------|---------|----------|--------|
| Gap analysis | Manual (drawer refresh) | `POST /gaps/{eng}/{stream}/analyze` | Suggestions in UI drawer |
| Draft teleology | Button | `POST /agents/{eng}/{stream}/draft-teleology` | Postgres teleology rows |
| Draft process tags | Button **or** baseline load event | `POST /agents/.../draft-process-tags` | `element_meta.aiSuggestion` |
| Draft ontology links | Button **or** graph ready event | `POST /agents/.../draft-ontology-links` | Stateless proposals in UI |
| Bridge gaps | Button on alignment | `POST /agents/.../bridge-gaps` | `solution_options` |
| Draft initiatives | Button (≥2 streams loaded) | `POST /agents/{eng}/draft-initiatives` | `initiatives` (alignment-score rows first, `source=heuristic`; AI rows appended when the model responds). Drafts a person wrote or edited stay (PB-110) |
| BPMN Structure Drafting | Button (Process BPMN tab) | `POST /api/v1/agents/{engagement_id}/{stream_type}/draft-bpmn-edits` → proposals; `POST /api/v1/agents/{engagement_id}/{stream_type}/apply-bpmn-edit` → apply | Stateless proposals (draft); Accept persists `process_states.bpmn_xml` on apply; audit events (`agent.bpmn_edits_drafted` / `agent.bpmn_edit_applied`) |

Scheduling note:

Per-engagement agent scheduling implemented (external cron). External runner POSTs `/api/v1/agents/run-due` with header `X-OTS-Cron-Secret` (env `OTS_CRON_SECRET`). See design spec: `docs/superpowers/specs/2026-08-17-agent-scheduling-design.md`.

**Event triggers (web):** `agent-trigger-service.ts` debounces 60s per engagement+stream; shows `AgentTriggerBanner` on completion.

Every agent mutation is audit-logged (`agent.*` events).

---

## 6. Feature integration flows

### 6.1 Consultant workshop journey

```
Create engagement → Load baselines → [auto draft tags]
    → Process map (tag, systems, gap drawer, Objectives panel)
    → Ontology (map thesaurus, goal links, [auto draft links])
    → Teleology (goals, submit)
    → Reality ↔ Objectives (baseline vs reality vs goals)
    → Alignment (heatmap, bridge gaps)
    → Initiatives (cross-stream draft)
    → Workshop (present, teleology chips, scoped co-edit, parking lot)
    → Sign-Off & Handoff (stakeholder approve; document pack, initiatives CSV)
    → PDF + audit export
```

### 6.2 Stakeholder verification / co-edit

Stakeholders (SSO role `stakeholder` or dev switcher) edit artefacts within assigned function units (tags, applications, labels, in-scope OWL/teleology), comment on BPMN steps, and approve items in **Review**. Untagged elements and consultant-only actions (baselines, agents, full BPMN XML) stay blocked. Consultants resolve feedback and iterate.

### 6.3 Admin / operator journey

```
docker compose up → API + web → verify /health
    → Ensure OPENROUTER_API_KEY in .env
    → (Optional) ots-ingest emit after ReferenceDocs update
    → Keycloak users/roles for SSO
    → Monitor audit trail; connector creds for live CRM/ticket preview
```

---

## 7. Authentication integration

```mermaid
sequenceDiagram
  participant Browser
  participant Next as Next.js
  participant Proxy as /api/auth/token
  participant KC as Keycloak
  participant API as FastAPI

  Browser->>Next: Sign in with SSO
  Next->>KC: Authorization code + PKCE
  KC->>Next: /auth/callback?code=
  Next->>Proxy: Token exchange (server-side)
  Proxy->>KC: POST token
  KC->>Proxy: access_token
  Proxy->>Next: tokens → sessionStorage
  Next->>API: apiFetch + Authorization Bearer
  API->>API: JWKS verify, actor for audit
```

Dev users: `alex/alex` (consultant), `jordan/jordan` (stakeholder).

---

## 8. Deployment topology (local / demo)

| Process | Command | URL |
|---------|---------|-----|
| Infra | `docker compose up -d postgres fuseki keycloak` | — |
| API | `uv run … uvicorn main:app --app-dir services/api --port 8000` | :8000 |
| Web | `cd apps/web && npm run dev` | :3001 |
| E2E | `cd apps/web && npm run test:e2e` | ports from `apps/web/config/endpoints.json` (PB-118): :3100 (auto default), :3101 (auto `sso-required` → API :8002 required) |

**Demo seed:** `eng-zenith-001` (Zenith Tech, O2C loaded, review items pending).

---

## 9. Environment variables (integration contract)

| Variable | Layer | Purpose |
|----------|-------|---------|
| `OTS_DATABASE_URL` | API | Postgres |
| `OTS_DB_NAME` | API | Another database on the configured server; ignored when `OTS_DATABASE_URL` is set |
| `FUSEKI_URL`, `FUSEKI_*` | API | Semantic store |
| `OTS_BASELINE_DIR`, `OTS_THESAURUS_DIR` | API | On-disk baselines |
| `OPENROUTER_API_KEY`, `OTS_LLM_MODEL` | API | Primary LLM |
| `ANTHROPIC_API_KEY`, `OTS_LLM_FALLBACK_MODEL` | API | Fallback LLM |
| `OTS_OIDC_ISSUER`, `OTS_AUTH_MODE` | API | JWT verification |
| `OTS_JIRA_*`, `OTS_SF_*` | API | Live connectors |
| `NEXT_PUBLIC_OTS_API_URL` | Web | API base |
| `NEXT_PUBLIC_OTS_OIDC_*` | Web | SSO client |
| `OTS_NEXT_DIST_DIR` | Web | Playwright dual-dev only; isolate Next `distDir` for `:3101` runs (default `.next`) |

---

## 10. Related documents

| Document | Purpose |
|----------|---------|
| [../README.md](../README.md) | Product introduction |
| [UserManual.md](./UserManual.md) | Day-to-day usage and command reference |
| [OPERATIONS.md](./OPERATIONS.md) | Lifecycle procedures (provision → retire) |
| [PRODUCT_BACKLOG.md](./PRODUCT_BACKLOG.md) | Open product backlog |
| [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md) | Completed backlog items |
| Playwright `e2e/consultant-parallel-discovery.spec.ts` | Consultant discovery demo (value stream + ontology + teleology) |
| [TODO-implementation-plan.md](./TODO-implementation-plan.md) | Legacy session log / implementation history |
| [superpowers/specs/2026-06-11-ots-phase1-design.md](./superpowers/specs/2026-06-11-ots-phase1-design.md) | Phase 1 UX and workflow spec |
| [superpowers/specs/2026-07-11-workshop-alignment-gap-bridge-design.md](./superpowers/specs/2026-07-11-workshop-alignment-gap-bridge-design.md) | Phase 2 alignment and workshop spec |
| [superpowers/specs/2026-07-13-actor-method-process-model-design.md](./superpowers/specs/2026-07-13-actor-method-process-model-design.md) | Actor–method process model |
| [superpowers/specs/2026-08-17-engagement-config-edit-design.md](./superpowers/specs/2026-08-17-engagement-config-edit-design.md) | Engagement config edit (Implemented 2026-08-17, PB-023 archived) |
| [../services/ingest/industry_agent/README.md](../services/ingest/industry_agent/README.md) | Industry-standards agent |
