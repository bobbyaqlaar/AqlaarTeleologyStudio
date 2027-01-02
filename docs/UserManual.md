# Ontology-Teleology Studio — User Manual

**Audience:** Consultants running client workshops, stakeholders approving artefacts, and platform admins operating agents and infrastructure.

**Prerequisites:** Full stack running (see §1). The web app talks to the API; a failed request shows **Couldn't load** or a write error, not sample records. Agents, alignment, ontology, and connectors need the API **and** Fuseki (and OpenRouter for AI drafts).

---

## 1. Starting the system (admin)

### 1.1 Infrastructure

From the repo root:

```bash
docker compose up -d postgres fuseki keycloak
```

Wait ~30 seconds for Keycloak to import the `ots` realm.

| Service | URL | Login |
|---------|-----|-------|
| Web app | http://localhost:3001 | — |
| API | http://localhost:8000/health | — |
| Fuseki admin | http://localhost:3030 | admin / admin |
| Keycloak admin | http://localhost:8081 | admin / admin |
| Postgres | localhost:5434 | ots / ots |

If `docker compose up` fails because port `5434` is busy, see [OPERATIONS §2.4](./OPERATIONS.md).

### 1.2 API server

Run from **repo root** (not `services/api` — uv cwd issue):

```bash
OTS_DATABASE_URL=postgresql+psycopg://<user>:<password>@localhost:5434/ots \
FUSEKI_URL=http://localhost:3030 \
OTS_BASELINE_DIR=data/baselines \
OTS_THESAURUS_DIR=data/thesaurus \
uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel \
  --with "psycopg[binary]" --with anthropic --with python-dotenv \
  --with httpx --with alembic --with reportlab --with "pyjwt[crypto]" \
  python -m uvicorn main:app --app-dir services/api --port 8000
```

Verify: `curl -f http://localhost:8000/health` is healthy only when the body says `"status":"ok"`. That means Postgres and Fuseki both answered. HTTP 503 means Postgres is down or was not measured. See [OPERATIONS §2.5](OPERATIONS.md).

### 1.3 Web app

```bash
cd apps/web && npm install && npm run dev
```

Open http://localhost:3001 (default; port 3000 is reserved for AgenticFramework).

### 1.4 LLM agents (admin)

Agents need `OPENROUTER_API_KEY` in the repo-root `.env` (loaded by the API). Optional Claude fallback: `ANTHROPIC_API_KEY`.

| Variable | Default | Purpose |
|----------|---------|---------|
| `OPENROUTER_API_KEY` | — | **Required** for AI drafting |
| `OTS_LLM_MODEL` | `openrouter/auto` | OpenRouter model |
| `OTS_LLM_FALLBACK_MODEL` | `claude-opus-4-8` | Claude if OpenRouter fails |
| `OTS_LLM_PROVIDER` | unset (`hosted`) | `ollama` sends every drafting call to a local model and **disables the fallback**; the API suite sets it, and you may in dev (PB-124). `stub` uses no model: fixed answers that start with `[stub]` and show `(stub)` as their source, for the e2e suite; the API will not start with it unless `ENVIRONMENT` is a dev profile (PB-129). Any other value stops the API from starting |
| `OTS_OLLAMA_MODEL` | `qwen3:4b` | Local model, when `OTS_LLM_PROVIDER=ollama` |

Without a key, gap analysis still returns heuristic suggestions, and the **Gap suggestions** drawer says *AI unavailable* so they are not mistaken for the model's; drafting buttons say *The AI model is unavailable, so nothing was drafted. Try again later, or carry on by hand.* The reason is in the API log only (PB-172).

### 1.5 SSO (optional)

**Dev users** (realm `ots`):

| Username | Password | Role |
|----------|----------|------|
| alex | alex | Consultant |
| jordan | jordan | Stakeholder |

In the web header, use **Sign in with SSO**. When you are not signed in (optional or off auth), the **Role** radio sets consultant vs stakeholder and sends demo identity headers. After SSO, the header shows your name and **Sign out**. The engagement list and workspace pages show **sign-in**, **couldn't load**, or **empty** as separate states — a 401 is not “no engagements yet”, and a failed request (5xx or unreachable) is not sample records.

A direct link to an engagement works the same way. If you are signed out it says **Sign in required**, and signing in brings you back to that page. If your access does not include it, it says **You cannot see this**. If the service is down it says **Could not load engagement**, and **Try again** loads it once the service is back. **This screen failed to render** means a fault in the app itself.

### 1.6 Ingestion pipeline (admin)

Regenerate the generic (APQC) and telecom (eTOM) baselines after updating `ReferenceDocs/`:

```bash
uv run ots-ingest parse-apqc
uv run ots-ingest parse-moda
uv run ots-ingest emit --industry generic --stream all
uv run ots-ingest emit --industry telecom --stream all
uv run ots-ingest validate
uv run ots-ingest thesaurus-dedup --dry-run
uv run ots-ingest thesaurus-dedup
```

Output lands in `data/baselines/{industry}/` and `data/thesaurus/`. For the 11 APQC
**industry** baselines (retail, utilities, healthcare, …), use the industry-standards
agent instead — see §12.5. Both paths share the same deterministic, validated pipeline.

---

## 2. Roles and permissions

| Role | Can do | Cannot do |
|------|--------|-----------|
| **Consultant** | Full edit of BPMN XML, OWL, teleology; load baselines; run agents and connectors; submit for review; resolve feedback | Approve own submissions |
| **Stakeholder** | Edit in-scope artefacts (function and application tags, labels, ontology classes, teleology rows for assigned function units or stream-level rows); comment; approve/reject in Review | Load baselines; save full BPMN XML; run agents; edit connectors; edit **untagged** steps/classes or out-of-scope units |
| **Admin** | Operate stack, env, Keycloak, ingest; no separate UI — uses consultant + infrastructure tools | — |

**Scope:** When unsigned, the header **Role** radio sets the role the app sends; its function units only decide what the screen offers. After SSO, role comes from the session. The API takes function units from the engagement's participant record, and answers *Engagement not found* to anyone not on it. A consultant manages that record under **Settings & Governance → People** (§ 3.4). If the record says stakeholder, a consultant is a stakeholder on that engagement. Untagged elements are consultant-only until tagged.

When unsigned, toggle role in the header **before** approving in Review. A full page reload resets to consultant unless an SSO session is active.

---

## 3. Consultant — engagement setup

### 3.1 Create an engagement

1. Go to **Engagements** → **New engagement**.
2. Enter **Engagement name** and **Client**.
3. Choose **Industry baseline** (e.g. *Telecom (TM Forum eTOM)* for eTOM process names).
4. Click **Create and open streams**.

You land on the value-stream grid (O2C, P2P, C2M, H2R, T2R).

### Engagement config edit

Open an engagement, click **Config**. Consultants can edit function units (ordered subset) and value streams (label, order, enable/disable). Turning a stream off hides it from workshop but preserves process and ontology data. Save applies `PATCH /api/v1/engagements/{id}/config`.

### 3.2 Load baselines

1. For each relevant stream, click **Load baseline** on the card.
2. Badge changes to **Loaded**.
3. When the API is up and you are a consultant, an **AI draft ready** banner may appear after load — auto-drafted process tags. Click **Open process map** to review.

**Tip:** Load at least **two streams** (e.g. O2C + P2P) before running **Draft initiatives with AI**.

### 3.3 Dashboard overview

`/engagements/{id}` shows client summary, baselines loaded count, and **Consultant toolkit** cards:

- **Reality ↔ Objectives** — baseline vs customized process vs teleology; **Ask** rail for show-and-tell (sidebar after Teleology)
- **Workshop mode** — full-screen presenter with scoped co-edit + Ask (rail / focus / discuss)
- **Alignment** — heatmap vs teleology
- **Initiatives** — cross-stream transformation candidates

**Exports & audit** card: download PDF, open audit trail.

The path above the page title leads back up, to the engagement and to the list of engagements. The step bar moves between the steps.

### 3.4 People on an engagement

Creating an engagement adds only you. Only consultants can create one.

1. Gear icon in the header → **People** → **Open people**.
2. **Add person** → pick someone → set name, role and function units → **Add to engagement**.
   The list holds people who signed in within the last 12 months. Someone missing must sign in and open **Engagements** once.
   People already on the engagement stay on it, however long ago they signed in.
3. **Edit** changes name, role or function units. **Remove** asks first.

- A stakeholder edits and approves in their function units. With none, only what belongs to no function.
- Someone who signs in as a stakeholder cannot be made a consultant here.
- An engagement always keeps one consultant. To leave or step down, add another first.
- Removing someone ends their access at once. Their comments, approvals and audit entries stay.
- If someone else changed the same person meanwhile, your save is refused and shows what is stored now.
- A change reaches someone with the app open on their next page, or when they return to the window.

### 3.5 The client's applications and platforms

Two lists: the applications the client runs today, and the platforms they run on. Process steps and initiatives choose
from the applications.

1. Gear icon in the header → **Applications and platforms** → **Open applications** or **Open platforms**. The two screens
   work the same way, and each links to the other.
2. **Add application** or **Add platform** → only the name is needed. Add the owner (a function, a contact, or both), whether it was bought
   or built, and the date it came into use when you know them. What you leave empty shows as *not known*.
3. Nobody sure of the date? Tick **This date is approximate**: the list then shows the year only.
4. **Edit** changes these facts. A new name shows on every step and initiative at once. **Remove** asks first and cannot be undone.
5. To say what an application runs on, tick its platforms under **Runs on** when you add or edit it. Tick as many as you
   need. With none ticked the list says *Platform not known*.

- An application that a process step or an initiative names cannot be removed. The answer lists them: take it off them first. An accepted or dismissed initiative must go back to draft before you can change it.
- A platform that an application runs on cannot be removed. The answer lists the applications: untick it there first.
- Two applications of one client cannot have the same name, and neither can two platforms. One product can be in both
  lists: if steps run directly on ServiceNow, add it as an application too, and tick the platform under **Runs on**.
- A stakeholder reads both lists, and can add an application only while tagging a step of their own function.
- Vendors that were on steps before this list existed are in it already, with nothing known about them.

---

## 4. Consultant — process discovery

### 4.1 Open Process

From a loaded stream card → **Edit process**, or sidebar **Process**.

Default tab is **Steps** (Actor–Method): actors, methods, typed bindings, dataflow check.

Second tab is **BPMN diagram**: full editable map; `process_states.bpmn_xml` is the file of record. Legacy `/process-model` redirects here.

### 4.2 Steps (Actor–Method)

1. **Seed from baseline** to import tasks into step cards.
2. Bind actors / methods / inputs; reorder or add steps.
3. **Apply & check** for dataflow validation.
4. Step changes regenerate and **write** BPMN storage.

### 4.3 BPMN diagram — customize and tag

The diagram has a light background in dark mode too, so that its lines and labels can be read.

1. Open **BPMN diagram** tab (or `?view=bpmn`).
2. Click a task on the canvas or **Process steps** list.
3. **Function unit** — pick one of 11 enterprise functions (Sales, Finance, Operations, …).
4. **Applications** — add what the step runs on: one of the client's applications, a suggestion (e.g. Salesforce), or **Another application…** to type a name. A new one also joins the client's list (§ 3.5).
5. **Save process**; use **Refresh steps from diagram** when Steps should match an edited diagram.

### 4.4 AI assistance

| Action | How |
|--------|-----|
| Gap suggestions | **Gap suggestions** drawer — auto-refreshes; calls gap analysis API. When the model did not answer, the header reads *AI unavailable · …* and the open drawer says only the rule-based checks ran. With no suggestions it reads *No gaps found.* when the model answered, and *The rule-based checks found nothing.* when it did not |
| Draft tags (manual) | **Draft tags with AI** on BPMN tab |
| Draft tags (auto) | Triggered on baseline load (banner on streams page) |
| Draft structure (BPMN) | **Draft structure with AI** on BPMN tab — returns proposal cards (op, rationale). Accept applies proposal (persists BPMN); Dismiss removes local proposal. |

For each AI process-tag suggestion: **Accept** applies the tag; **Dismiss** clears `aiSuggestion`.

### 4.5 Stakeholder comments

Use the comment thread on a selected BPMN step. Comments appear in **Review** for resolution.

---

## 5. Consultant — ontology mapping (OWL)

### 5.1 Open ontology workspace

Sidebar **Ontology (OWL)** for the active stream.

### 5.2 Graph and class editor

- **React Flow graph** — `subClassOf` and `precedes` edges.
- **Concept list** — select a business concept; edit its **Name** and **Owning function** under **Details**, then **Save concept**. *Not assigned* takes the owner off. **Discard changes** goes back to what is stored.
- **Add business concept** (consultants, top of **Details**) — for a concept the template does not have, for example *Endorsement*. Give it a name and, if you know it, an owning function, then **Add concept**. A custom process starts with one concept, *Business concept*: rename it, and add the rest here.
- **One name, one concept** — a name that already exists in any active process of the engagement is refused, when you add or rename; capitals and extra spaces do not make a difference. The message says which process has it. If both processes need it, add the process to the name: *Invoice (Order to Cash)*. A process that is switched off, or loaded later, is not compared.
- **What the answers mean** — *Refused by the data model rules* (a name is missing or over 200 characters, or the function is not in the engagement's directory), *Not stored* with the reason (for example a taken name), and *Data service unavailable* (your change may not have been stored). In all three your text stays.
- **Unsaved text is saved first** when you open another concept, add one, validate, or leave the page. If that is refused, nothing else happens and the screen says why.
- **Validate data model** — checks every concept against the same rules and lists the issues; it changes nothing. Step, goal and thesaurus links are not checked.
- **Remove concept** (consultants) — on a concept that a consultant added. It asks first, because it cannot be undone. The concepts a process came with, *Business concept* included, have no such button: rename them.
- **A concept in use is not removed.** The answer lists what links to it: process steps and goals (unlink them under **Links**), thesaurus concepts (remove the mapping), engagement seeds (**Demote**), process variables and method parameters, and connector fields. Take those off, then remove it. If a seed's mapping is already gone, map the same thesaurus concept again, and **Demote** appears.
- AI solution options that mention a removed concept keep its name.

### 5.3 Thesaurus mapping

1. In **Thesaurus**, choose framework (APQC / eTOM / SID / **Schema.org** / **Dublin Core**).
2. Search concepts (e.g. `order`).
3. Click **Map** on a result — creates `ots:mapsToConcept` in Fuseki.
4. For Schema.org / Dublin Core maps, and APQC PCF concepts with a reviewed eTOM equivalent (consultant): click **Promote to engagement seeds** to copy the canonical type into the engagement seeds graph and link with `owl:equivalentClass`. An APQC concept is promoted to its eTOM equivalent and keeps its APQC name; 30 have one (for example 10.3 *Maintain assets*), and the others show no Promote button (PB-126). Use **Demote** to remove the stub when unused.
   - **Promote** and **Demote** are shown **per mapped concept**: the API returns `promotedConcepts` on the class, so a concept that was never promoted no longer offers Demote (PB-127). If the server does not send that field, the row reads *Seed state unknown* and offers neither control rather than guessing.
   - While a map, promote, demote or unmap is in flight the control says so (*Promoting…*, *Mapping…*). If the server has not answered in 8 seconds a banner says so and does **not** claim failure — the write often still lands (PB-125).
   - Results of your own actions and news from background jobs now use **two separate banners**, so an automatic link draft failing can no longer overwrite *Promoted seed for …* (PB-127).

### 5.4 BPMN links and goal traceability

- **BPMN links** — connect class to process step.
- **Goal links** — `ots:supportsGoal` from class to teleology goal.

### 5.5 AI ontology links

| Action | How |
|--------|-----|
| Manual draft | **Draft links with AI** |
| Auto draft | On first graph load — banner + suggestions panel |

**Apply** or **Dismiss** each proposed BPMN link and concept mapping.

---

## 6. Consultant — teleology capture

**The client's purpose** is the first section of the page: why the client is in business, and what it wants for each
business value. Everyone on the engagement reads it; a consultant writes it.

1. Click **Edit purpose**. Write one paragraph of at most 500 characters.
2. Add what the client wants for a business value, one ambition per line. All of them are optional.
3. Click **Save purpose**. The page shows who changed it last, and when.

If someone else changed it while you were typing, the save is refused and your text stays: copy what you need, close
the window, and open it again. The purpose needs no approval. It can be rewritten, not emptied. Goals you are editing on the same page are not
touched.

1. Sidebar **Teleology** (or **Continue to teleology** from ontology).
2. Select stream row or function drill-down.
3. Add **goals**, **gaps**, **ambitions**. Under **Business values**, say what this should do for Revenue, Cost, Customer experience and Time to market, and, under *Internal*, for Internal - Experience (the client's own people and their systems), Enterprise risk management and Brand enhancement. Leave empty what it does not serve.
4. **Save row** after edits.
5. Optional: **Draft with AI** — agent drafts from tagged process + ontology + comments. Drafted objectives, gaps, ambitions and business values are added below the ones already there; objectives come without a measure. Remove the ones you do not want. Unsaved changes in the editor are saved before a draft, a submit, an added row, a move to another row or stream, or a link to another page; if they cannot be saved, nothing else happens and the page says why. The browser's Back saves too, but cannot tell you if that fails. On reload or close the browser asks first. **Add an item with + before you leave: text still in an “Add…” box is not saved.**
6. **Submit for review** when ready — status becomes *in review*.

**View alignment** CTA jumps to the alignment heatmap.

---

## 7. Consultant — discovery analysis

### 7.1 Alignment heatmap

`/engagements/{id}/alignment`

- Per-stream tabs (O2C, P2P, … loaded streams).
- Heatmap: function units colored by alignment score (0–100).
- Drill-down: current evidence vs teleology ambitions.
- Scores join Postgres tags + Fuseki mappings + goal links.

### 7.2 Bridge gaps (stream-scoped)

1. Click **Bridge gaps with AI**.
2. Review **Solution options** cards.
3. **Accept** — folds title into draft teleology ambitions where applicable.
4. **Dismiss** — removes from active draft set.

Accepted options surface in **Review**.

---

## 8. Consultant — transformation roadmap

### 8.1 Initiative candidates (cross-stream)

`/engagements/{id}/initiatives`

**Write one by hand** (one loaded process is enough):

1. Click **New initiative**. A name and at least one process are required; the
   summary, timing, functions, applications, business values and the gaps it covers are optional.
2. To say "build this instead of that", use **Add application…**: one of the client's applications, a suggestion, or
   **Another application…** to type a name. Then choose **Replaces** or **Changes**, and under **What changes** write
   which features, if it is not all of it. A name you type joins the client's list (§ 3.5) at once, also if you
   discard the form.
3. Under **Business values**, write the effect you expect on each. An initiative with none says *No business value
   named*, here and on its card. That is a reminder: you can save and accept it.
4. Click **Save initiative**. The card reads *Written by hand*.

**Edit a draft** with **Edit** on its card. An accepted or dismissed initiative has
no Edit: click **Return to draft** or **Restore** first. If someone else changed it
while you were typing, the save is refused and your text stays; copy what you
need, then **Discard changes** shows their version.

What you typed is saved first when you draft with AI, open another form, pick
another process or follow a link. If it cannot be saved, the page stays and says why.

**Draft with AI** (needs ≥2 loaded processes):

1. Click **Draft initiatives with AI**.
   - If the model did not answer, a **warning** banner says *The AI model was unavailable* — with the candidates drafted from alignment scores, or *Nothing new was drafted* when there were none.
   - If the model answered with nothing new, an info banner names the model and says nothing new was drafted.
   - A new draft replaces only the drafts nobody touched. What a person wrote or edited stays, and a candidate with the same name is left out; the banner counts those.
2. Review cards — each shows how it links its processes. AI does not say what an initiative replaces: **Edit** a draft to add that.
3. **Accept** or **Dismiss** per initiative.

Use initiatives for the “bigger picture” beyond single-stream solution options.

### 8.2 Reality ↔ Objectives

`/engagements/{id}/reality`

Primary compare surface for interviews:

| Pane | Content |
|------|---------|
| Baseline | Industry template steps from disk |
| Enterprise reality | Current customized process (tags, applications, labels) |
| Objectives | Teleology goals/gaps/ambitions; click to highlight implementing steps |

**Ask** (right rail by default): hybrid prompt queue (fixed script + gap-driven). Switch **Focus** for one-question wizard or **Discuss** for chat-style. Micro-edits **Apply** immediately; **Skip** defers in-session; **Park** sends to the parking lot / Review.

Top strip shows alignment score and count of steps weakly linked to teleology. Use **Present this stream** to jump into Workshop mode (same Ask session model).

### 8.3 Interview session (recommended)

1. Load baselines (consultant).
2. Open **Reality ↔ Objectives** — walk baseline vs reality vs goals; use **Ask** to drive the interview.
3. Switch role to **Stakeholder** (dev switcher) with their function units — they edit in-scope tags/applications/labels; consultant keeps full BPMN edit + agents.
4. Open **Workshop mode** for step-by-step presentation (Ask rail, objective chips, baseline-diff badge).
5. Finish in **Review** for approvals.

### 8.4 Workshop mode

`/engagements/{id}/workshop`

Full-screen presenter (no app sidebar). Same **Ask** modes as Reality (rail / focus / discuss) beside the slides.

| Slide type | Content |
|------------|---------|
| Welcome | Client + loaded streams |
| Stream intro | Per-stream overview |
| Step spotlight | Function/main application/label (scoped edit), teleology chips, baseline-diff badge, ontology, comments |
| Ontology | Class summary for stream |
| Teleology | Goals and gaps |
| Wrap-up | Alignment scores |

**Navigation:** Agenda rail (desktop), progress strip, **Back** / **Next**, arrow keys.

**Parking lot** — open questions saved as comments for the review queue.

**Exit** returns to engagement dashboard.

---

## 9. Consultant — connectors (optional)

`/engagements/{id}/connectors`

1. **Connect** Salesforce or Jira (needs `OTS_SF_*` / `OTS_JIRA_*` in API `.env`).
2. Review **field mappings**; edit source/target fields.
3. **Preview import** — live sample values per mapped field.
4. **Apply** — writes `connectorData` into process element meta.

Without credentials, connect returns a clear error (no mock pretend-success).

---

## 10. Stakeholder — review and approval

1. Go to **Sign-Off & Handoff**, step 7 (`/engagements/{id}/handoff`; the old `/review` leads there).
2. Switch header role to **Stakeholder** (or sign in as jordan).
3. Queue shows: stream approvals, teleology rows, BPMN feedback, accepted options/initiatives.
4. **Approve** or **Reject** scoped items.
5. Consultant switches back to resolve feedback and resubmit.

The **Handoff** card below the queue says whether the work is signed off: every process that is switched on and loaded is approved. Anyone on the engagement can take two files from it:

- **Download document pack** (PDF): who approved each process and when, the approved target-state rows with their gaps, and the accepted initiatives with the applications they replace or change. What is not approved is left out and counted. Until sign-off every page says *DRAFT - NOT SIGNED OFF*. Something changed after its approval says *Edited after approval*.
- **Download initiatives** (CSV, opens in Excel): one line for each accepted initiative. *Replaces* and *Changes* name the applications, with the note in brackets. The *Origin* column has the words of the initiative's card: *Written by hand*, *From alignment scores* or *AI draft*, the last two with *, edited* once a person changed it.

---

## 11. Consultant — exports and governance

### 11.1 PDF export

Engagement dashboard → **Exports & audit** → **Download PDF**.

Or: `GET /api/v1/engagements/{id}/export.pdf?watermark=CUSTOM`

### 11.2 Audit trail

`/engagements/{id}/audit` — chronological events with actor, action, detail. **Export CSV** for compliance.

Every mutation (baseline load, tag, agent run, approval) is logged.

Every change to a process's data model is logged too: a concept added, changed or removed, a step, goal or thesaurus concept linked or unlinked, a seed promoted or demoted, a reload. An action that changes nothing is not. If a change is saved but cannot be logged, the screen says so: reload to see the change, and tell the person who looks after the studio.

---

## 12. Admin — running and monitoring agents

### 12.1 Verify agents via API

```bash
# Gap analysis (heuristics + LLM)
curl -s -X POST http://localhost:8000/api/v1/gaps/eng-zenith-001/o2c/analyze | python3 -m json.tool
# Expect source: "heuristic+llm" (OpenRouter), "heuristic+llm(claude)" (fallback),
# or "heuristic+ollama" under OTS_LLM_PROVIDER=ollama; at most 6 model suggestions.
# Plain "heuristic" means the model produced nothing usable: the API log has a
# "fell back to heuristics" warning naming the cause.

# Draft process tags
curl -s -X POST http://localhost:8000/api/v1/agents/eng-zenith-001/o2c/draft-process-tags | python3 -m json.tool
```

### Cron-run agent schedules (admin)

Call due-run endpoint to process per-engagement scheduled drafts. Example:

```bash
# every 15-60m
curl -X POST -H "X-OTS-Cron-Secret: $OTS_CRON_SECRET" http://localhost:8000/api/v1/agents/run-due
```

If `OTS_CRON_SECRET` unset → endpoint returns HTTP 503. See OPERATIONS.md and spec for details.

### 12.2 Audit agent runs

```bash
curl -s http://localhost:8000/api/v1/audit/eng-zenith-001 | python3 -m json.tool
```

Look for `agent.teleology_drafted`, `agent.process_tags_drafted`, `agent.ontology_links_drafted`, `agent.bridge_gaps`, `agent.initiatives_drafted` with `source` in detail.

### 12.3 Automated regression

```bash
cd apps/web && npm run test:e2e
```

Requires `docker compose up -d postgres fuseki` (+ `keycloak` for SSO tests). Stop manual `npm run dev` first.

### 12.4 Troubleshooting

| Symptom | Fix |
|---------|-----|
| Ontology unavailable | Start Fuseki + API |
| Changes lost on reload / Couldn't load | API or Fuseki down — start §1.2–1.3; do not expect sample data |
| Drafting buttons fail | Set `OPENROUTER_API_KEY` in `.env`, restart API |
| Fuseki UI spins | Log in admin/admin at :3030 |
| SSO “Failed to fetch” | Use web token proxy (`/api/auth/token`) — already built in |
| Initiatives 409 | Drafting with AI: load ≥2 stream baselines. Saving an edit: it changed or left draft since you opened it |
| New industry not in the create dialog | Run `ots-industry-agent sync` (§12.5); the create dialog reads the live baseline catalog |

### 12.5 Keeping reference business processes up to date

The **industry-standards agent** keeps the shared reference process baselines aligned
with their source APQC industry PCF standards. Run it whenever a refreshed PCF PDF is
added under `ReferenceDocs/Industries/`, or on a schedule.

```bash
uv run ots-industry-agent list                 # industries the agent recognises
uv run ots-industry-agent check                # drift report (no writes); exits non-zero on change
uv run ots-industry-agent sync --all           # re-emit changed industries (idempotent)
uv run ots-industry-agent sync --industry retail --force   # force one industry
```

What a sync does per industry: parse the PDF → load or propose a value-stream
mapping (`mapping/streams_{slug}.yaml`) → derive the engagement profile
(`data/profiles/{slug}.json`) → emit TTL + BPMN + thesaurus → validate.

- **Curated mappings win.** Existing industry YAMLs are human-curated (no
  `AGENT-GENERATED DRAFT` marker) and are **never** overwritten. For a *new*
  industry the agent writes a draft file with that marker — review prefixes,
  then remove the marker to lock it.
- **Idempotent.** `sync` skips industries whose source PDF is unchanged (content hash in
  `data/baselines/.industry_manifest.json`) unless `--force`.
- **Optional LLM.** `sync --llm-refine` sharpens draft mappings only (needs API key).
- **Seed thesauri.** `check-seeds` / `sync-seeds` refresh Schema.org + Dublin Core SKOS.
- **Schedule it.** `check` exits non-zero when any industry is new/changed, so a cron job,
  CI workflow (open a PR on drift), or Claude Code routine can trigger a `sync` automatically.
  See `services/ingest/industry_agent/README.md` for cron/CI/routine examples.
- **Excluded:** telecom (uses the TM Forum eTOM baselines) and NACE (not an industry PCF).

New industries appear in the engagement **create dialog** automatically — it reads the live
baseline catalog (`GET /api/v1/ontology/baselines`), so no web change is needed.

---

## 13. Quick reference — consultant day

Those three artefacts are one discovery, not three sequential projects. The live path is `e2e/consultant-parallel-discovery.spec.ts`.

| Time | Activity | Where |
|------|----------|-------|
| Morning | Load O2C (spine) + a second stream; hop process / ontology / teleology | Streams, Process, Ontology, Teleology |
| Workshop | Same three notebooks on a facilitator screen | Workshop, Reality ↔ Objectives |
| Analysis | Alignment heatmap, bridge gaps | Alignment |
| Roadmap | Draft initiatives across streams | Initiatives |
| Close | Submit for review; sign off; download the document pack and the initiatives | Teleology, Sign-Off & Handoff |

---

## 14. Related documents

- [SPECS.md](./SPECS.md) — formal architecture specification
- [OPERATIONS.md](./OPERATIONS.md) — lifecycle operations (start, maintain, verify)
- [PRODUCT_BACKLOG.md](./PRODUCT_BACKLOG.md) — open work
- [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md) — completed backlog
- Playwright `e2e/consultant-parallel-discovery.spec.ts` — consultant discovery demo (value stream, ontology, teleology)
- [manual-test-script.md](./manual-test-script.md) — hands-on QA checklist
