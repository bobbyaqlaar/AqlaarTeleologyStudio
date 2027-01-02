# OTS — Manual Test Script

Step-by-step script to run the stack locally and verify every shipped
feature by hand. Written 2026-07-12 (main @ latest). All paths are
relative to the repo root.

> **Documentation:** [SPECS.md](./SPECS.md) · [UserManual.md](./UserManual.md) · [OPERATIONS.md](./OPERATIONS.md)

> **TL;DR run order:** docker infra → API → web app → walk the consultant
> flow → check PDF/audit/gaps endpoints → (optional) SSO → automated E2E.

---

## 1. Start the infrastructure (Docker)

```bash
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS
docker compose up -d postgres fuseki keycloak
```

Keycloak needs ~30 s on first boot (it imports the `ots` realm). Sanity checks:

| Check | Command | Expected |
|---|---|---|
| Keycloak realm | `curl -s http://localhost:8081/realms/ots/.well-known/openid-configuration \| head -c 100` | JSON starting with `{"issuer":"http://localhost:8081/realms/ots"` |
| Fuseki | `curl -s http://localhost:3030/$/ping` | a timestamp |
| Postgres | `docker exec ots-postgres-1 pg_isready -U ots` | `accepting connections` |

## 2. Start the API

```bash
cd /Users/mac/Documents/Bobby/Aqlaar/Apps/OTS
OTS_DATABASE_URL=postgresql+psycopg://<user>:<password>@localhost:5434/ots \
FUSEKI_URL=http://localhost:3030 \
OTS_BASELINE_DIR=data/baselines OTS_THESAURUS_DIR=data/thesaurus \
uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel --with "psycopg[binary]" \
  --with anthropic --with python-dotenv --with httpx --with alembic --with reportlab \
  --with "pyjwt[crypto]" python -m uvicorn main:app --app-dir services/api --port 8000
```

- [ ] `curl -f http://localhost:8000/health` is HTTP 200 and `"status":"ok"` (Postgres and Fuseki both answered). HTTP 503 is Postgres down or not measured. See OPERATIONS §2.5.
- On startup the API runs Alembic migrations automatically (stamps
  pre-Alembic databases, then `upgrade head`).

## 3. Start the web app

In a **new terminal**:

```bash
cd apps/web
npm run dev
```

Port **3001** is the OTS default (`npm run dev` binds `-p 3001`). Port 3000 is used by AgenticFramework.

---

## 4. Consultant flow (browser)

Mirrors the automated Playwright demo flow: a consultant loads a value stream,
then discovers process, ontology, and teleology on that engagement
(`e2e/consultant-parallel-discovery.spec.ts`).

### 4.1 Create an engagement
- [ ] Open `/engagements`, click **New engagement**.
- [ ] Fill *Engagement name* and *Client*; set *Industry baseline* to
      **Telecom (TM Forum eTOM)**; click **Create and open streams**.
- [ ] You land on `/engagements/<id>/streams` with five value-stream cards.
- [ ] In the industry table, the highlighted column starts where *Process family* ends and covers no
      other column, in a narrow window too (PB-170).
- [ ] Above the title, *Engagements* and the client name are both links, here and on Target State,
      Gap Analysis and Initiatives; no other step is named there (PB-174).

### 4.2 Load the O2C baseline
- [ ] In the *O2C · Order to Cash* card click **Load baseline**.
- [ ] Badge flips to **Loaded**; buttons change to **Edit process** / **View stream**.
- [ ] Click **Edit process** → BPMN editor renders ~20 eTOM tasks in lanes.
- [ ] Switch to dark mode: the diagram keeps a light background and stays readable (PB-173).

### 4.3 Tag a task with function + application
- [ ] In the *Process steps* list (right panel) click **Develop Sales Proposal**.
- [ ] *Selected step* panel appears; set *Function unit* → **Sales**.
- [ ] The task list entry now shows a **Sales** tag (colored dot).
- [ ] In *Applications*, use "Add application…" → pick **Salesforce**; a Salesforce badge appears.
- [ ] Use it again → **Another application…** → type **Quote Desk** → **Add**; a second badge appears.
- [ ] Gear icon → **Open applications**: both are listed, with *not known* for every other fact. Remove Quote Desk:
      it is refused and names the step (PB-108).
- [ ] On the same screen → **Platforms** → **Add platform** → **AWS**. Back under **Applications**, edit Salesforce and tick
      **AWS** under **Runs on**: the list says *Runs on: AWS*. Remove AWS under **Platforms**: refused, names Salesforce.
- [ ] **Reload the page** — tags survive (persisted in Postgres, not client state).

### 4.4 AI gap analysis (OpenRouter primary; `ollama` in tests)
- [ ] The *Gap suggestions* drawer below the canvas refreshes after tagging.
- [ ] With `OPENROUTER_API_KEY` set you should see **rich, sentence-level
      suggestions** (missing steps, hand-off risks) from OpenRouter
      (`heuristic+llm`) — not only "missing function tag" heuristics.
      Claude appears only as fallback (`heuristic+llm(claude)`).
- [ ] Make the model unreachable (dev: no OpenRouter or Claude key; under
      `OTS_LLM_PROVIDER=ollama`: the `ollama serve` daemon stopped — `ollama
      stop` only unloads the model) and edit the map: the drawer's
      collapsed header reads **AI unavailable · …**, and opened it says the AI
      model was unavailable, so only the rule-based checks ran (PB-133). With a
      working model the note is absent, and an empty answer reads
      *No gaps found.*
- [ ] **Draft initiatives with AI** with the model down: a **warning** banner
      says *The AI model was unavailable*, even when nothing was drafted.
- [ ] Any other **Draft with AI** button with the model down: *The AI model is unavailable, so nothing was
      drafted…*, and no provider name, link or id on the screen. The API log has the reason (PB-172).
- [ ] **New initiative** (PB-110): Save with no name says so under the buttons;
      with a name, the card reads *Written by hand*. **Edit** an AI draft, type,
      then click **Draft initiatives with AI**: both your initiatives are still
      there, the edited one with your text. **Accept** one: it has no **Edit**
      until **Return to draft**.
- [ ] In the initiative form, leave **Business values** empty (PB-109): the form and, after saving, the card say *No
      business value named*. **Accept** works all the same.
- [ ] In the initiative form, **Add application…** → **Salesforce** (PB-108): Save asks whether it replaces or
      changes it. Choose **Replaces**, save: the card reads *Replaces: Salesforce*. In
      **Settings & Governance → Applications**, **Remove** Salesforce: refused, and the answer names the initiative.
- [ ] With `OTS_LLM_PROVIDER=ollama` the source reads `heuristic+ollama` and
      there is **no** fallback — a dead daemon raises `LlmUnavailable` rather
      than reaching a hosted model (PB-124). Expect it to be **slow**: this
      endpoint measured **79.0s**, and an unrelated `GET …/progress` took
      **40.8s** while it was in flight (PB-130).

### 4.5 Thesaurus concept mapping
- [ ] Click **Ontology** (top right of the process page).
- [ ] Wait for the graph + class tree (Fuseki-backed); a class is auto-selected.
- [ ] In *Thesaurus*, type `order` in "Search concepts…" (framework: APQC PCF).
- [ ] Click **Map** on any result → status shows *"Mapped … to thesaurus concept."*
      The button reads *Mapping…* while the write is in flight; if the server
      has not answered in 8s a banner says so without claiming failure (PB-125).
- [ ] Search `maintain assets` and map *Maintain assets* (10.3) → **Promote to engagement seeds** appears; click it → **Demote** replaces it (PB-126).
- [ ] Map *Develop property strategy and long term vision* (10.1.1) → no Promote button: it has no eTOM equivalent.

### 4.5a Business concepts (plan S16)
- [ ] Open **Data Model** of a **custom** process. The banner says *Custom process — add business concepts here*.
- [ ] **Add business concept** → **Add concept** with no name → *Refused by the data model rules*, "A business concept needs a name."
- [ ] Type a name that a loaded template has, for example `establish customer management measures` (O2C) → *Not stored*, naming *Order to Cash*. The text stays.
- [ ] Type `Endorsement`, pick a function, **Add concept** → *Added “Endorsement”.*; it is selected. **Reload**: it is still there.
- [ ] Change its name, then click another concept → *Your changes to … were saved.*
- [ ] `docker stop ots-fuseki-1`, add one → *Data service unavailable*, text kept. `docker start ots-fuseki-1` and **Reload**: the concepts added before are all there (PB-155).
- [ ] Map `Endorsement` to a thesaurus concept, then **Remove concept** → confirm → *Nothing was removed*, and the mapping is listed. Remove the mapping, **Remove concept** again → *Removed “Endorsement”.* **Reload**: it is gone (PB-156).
- [ ] *Business concept*, which came with the process, has no **Remove concept**.
- [ ] As a **Stakeholder**: no **Add business concept** and no **Remove concept**.

### 4.6 Teleology
- [ ] Go to `/engagements/<id>/teleology`. The first section is **The client's purpose**: *Nobody has written it yet*
      (PB-109).
- [ ] Type a gap in the goal editor, do not save. Click **Edit purpose** → **Save purpose**: *Write the purpose
      first.* Write one sentence, and two lines under **Enterprise risk management** → **Save purpose**: the page shows
      only that value, your name and the time. The gap is still in the editor.
- [ ] Open **Edit purpose** in two windows. Save in one, then in the other: refused with the name of who changed it,
      and the text stays.
- [ ] As a stakeholder on the engagement: the purpose is there, **Edit purpose** is not.
- [ ] In the goal editor, **Business values** has four, then **Internal** with three. Add one under **Brand
      enhancement** and save: the table shows *Brand · 1*. **Gap Analysis** has three columns under *Internal*.
- [ ] The O2C stream row is auto-created and selected.
- [ ] Type a goal in "Add goal…" and press Enter → item appears in the list.
- [ ] Click **Save row** → *"Teleology row saved."*
- [ ] Click **Submit for review** → *"Submitted for stakeholder review."*
      (badge flips to *in review*).

### 4.6b Reality ↔ Objectives + scoped co-edit
- [ ] Sidebar **Reality ↔ Objectives** → three panes (Baseline / Enterprise reality / Objectives).
- [ ] Top strip shows **Alignment score** and weak-link count; objectives pane lists the goal from §4.6.
- [ ] Click a reality step → navigates toward Process editor.
- [ ] Switch role to **Stakeholder** (function units include Sales if testing the tagged task).
- [ ] On Process, select the Sales-tagged step → Applications editable; untagged / out-of-scope steps not editable.
- [ ] Workshop mode step slide shows **Differs from baseline** / teleology chips when applicable.

### 4.7 Review & approve as stakeholder
- [ ] Creating an engagement adds only you. Add the stakeholder: gear icon →
      **People** → **Open people** → **Add person** → pick **Stakeholder** →
      tick **Sales** → **Add to engagement** → *"Stakeholder was added."*
      The dialog says the list covers *the last 12 months*.
      Not in the list? Switch the role to **Stakeholder** on **Engagements** once.
- [ ] Your own row says *The only consultant* and has no **Leave**.
- [ ] **Remove** on the stakeholder asks first. Press Escape: they are still there.
- [ ] Go to `/engagements/<id>/handoff`; the queue shows **O2C stream teleology**
      as *in_review*.
- [ ] In the header, open the role switcher (says *consultant*) → pick
      **Stakeholder**. (Role is client-side state — switch it *on* this
      page; a full page reload resets it to consultant.)
- [ ] Click **Approve** on the teleology row → *"O2C stream teleology approved."*
      and the badge turns *approved*.
- [ ] The **Handoff** card says *Not signed off* and names what is still to approve.
      **Download document pack** gives a PDF marked *DRAFT - NOT SIGNED OFF* with the
      goal you just approved; **Download initiatives** gives a CSV with *Replaces* and *Changes* columns.

---

## 5. API features (browser or curl)

### 5.1 Watermarked PDF export
- [ ] Open `http://localhost:8000/api/v1/engagements/eng-zenith-001/export.pdf`.
- [ ] Expect: engagement meta + participants, value-streams/approvals table,
      process snapshot table (for engagements with a loaded stream),
      teleology matrix, **diagonal watermark** on every page, footer with
      timestamp + page number.
- [ ] Custom watermark: append `?watermark=ZENITH%20TECH%20CONFIDENTIAL`.
- [ ] Try your engagement from §4: `/api/v1/engagements/<id>/export.pdf` —
      the tagged task shows its function unit + applications in the snapshot.

### 5.2 Audit trail
- [ ] `http://localhost:8000/api/v1/audit/<engagement-id>` — every mutation
      from §4 is there (engagement.created, stream.baseline_loaded,
      process.element_tagged, teleology.*, stream.approval_changed,
      engagement.exported…), newest first, with actor + detail.
- [ ] Rename a business concept: one `ontology.concept_changed` entry with the old and the new name. Save it
      again unchanged: no second entry (PB-175).
- [ ] CSV download: `.../api/v1/audit/<engagement-id>/export.csv`.

### 5.3 Gap analysis endpoint directly
```bash
curl -s -X POST http://localhost:8000/api/v1/gaps/eng-globex-002/o2c/analyze | python3 -m json.tool
```
- [ ] `"source": "heuristic+llm"` (OpenRouter primary), `"heuristic+llm(claude)"` if Claude fallback used, or `"heuristic+ollama"` with `OTS_LLM_PROVIDER=ollama`, with at most 6 suggestions from the model. Heuristic suggestions always present. A plain `"heuristic"` means the model produced nothing usable; the API log then carries a `fell back to heuristics` warning with the cause.

---

## 6. SSO — web + API (optional)

Keycloak must be running (`docker compose up -d keycloak`). Demo users: `alex/alex` (consultant), `jordan/jordan` (stakeholder).

### 6.1 Web login (PKCE)

- [ ] Header role switcher → **Sign in with SSO** → Keycloak login → redirect back.
- [ ] Header shows **Alex Morgan** (consultant) or **Jordan Lee** (stakeholder).
- [ ] Token exchange uses `/api/auth/token` proxy (no browser CORS to Keycloak).
- [ ] Stay signed in across access TTL via refresh (`POST /api/auth/refresh`).

Automated: `npm run test:e2e -- e2e/sso-login.spec.ts`

- [ ] In strict mode (§ 6.2), signed out, open a direct link such as `/engagements/<id>/workshop` → **Sign in required** with **Sign in with SSO**, and after login you are back on that page.
- [ ] Stop the API and reload it → **Could not load engagement**. Start the API and click **Try again** → the page loads.

Automated, on a production build: `npm run test:e2e:production`. It builds the app and needs no Docker service. Expected: **10 passed** (2026-12-27, PB-152).

### 6.2 API bearer token (optional manual)

Automated coverage: `npx playwright test --project=sso-required` proves strict-mode unauth `/engagements` shows the SSO prompt with no mock cards, then authenticated reads/mutations succeed against the required-mode stack. The project **fails closed** if Keycloak is down. Expected with `sso-login`: **9 passed** (2026-12-27, PB-151). It needs `OTS_E2E_SSO_PASSWORD_ALEX` and `OTS_E2E_SSO_PASSWORD_JORDAN` in the shell; both are in `.env`. If the API answers 401 *Token is missing the "aud" claim*, the Keycloak container is older than `infra/keycloak/ots-realm.json`, which it reads only once: `docker compose up -d --force-recreate keycloak` (this drops anything added to that container by hand; `alex` and `jordan` keep their ids, PB-157). Keep the curl flow below as an optional manual spot check.

- [ ] Strict mode: restart API with `OTS_OIDC_ISSUER=http://localhost:8081/realms/ots OTS_AUTH_MODE=required` → tokenless mutations return **401**.

```bash
TOKEN=$(curl -s -X POST http://localhost:8081/realms/ots/protocol/openid-connect/token \
  -d grant_type=password -d client_id=ots-web -d username=jordan -d password=jordan \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

curl -s -X PATCH http://localhost:8000/api/v1/engagements/eng-zenith-001/streams/p2p/approval \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" \
  -d '{"approvalStatus":"in_review"}'
```

- [ ] Audit trail shows actor **Jordan Lee / stakeholder**.

---

## 7. Automated E2E (any time)

```bash
cd apps/web && npm run test:e2e
```

- Needs `docker compose up -d postgres fuseki` (+ `keycloak` for SSO tests).
- **Stop any manually running `npm run dev` first, and any API on port 8000.**
  The run stops if one is listening: it would write to your own database.
- Everything the suite creates goes to the database `ots_e2e`, which the run deletes.
- The suite's own API answers AI steps from a **stub**, not a model
  (`OTS_LLM_PROVIDER=stub`, PB-129): banners read `(stub)` and drafts start with
  `[stub]`. It needs no `ollama` and no API key.
- [ ] The real ollama path has its own test, from the repo root with
      `ollama serve` running:
      `OTS_LIVE_OLLAMA=1 uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests/test_llm_live_ollama.py`.
      Expected last lines: `LIVE OLLAMA TEST: passed against the real daemon`.
      Without the variable it prints `NOT RUN`, which is not a pass.
- [ ] Expected, `--project=chromium --workers=1`: **8 passed, 2 skipped, 0 failed** in about 3.9 min
      (2026-12-25, PB-142). Any failure is new. If several specs stop on pages
      that never load, run `docker ps` first: Fuseki may have stopped. The
      two skipped tests are `sso-login`, which skips itself without Keycloak.

Demo script only: `npm run test:e2e -- e2e/demo-script.spec.ts`  
Reality + scope only: `npm run test:e2e -- e2e/reality-scoped-edit.spec.ts`

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Ontology page: "Ontology service unavailable" | Fuseki or API down — `docker compose up -d fuseki` and restart step 2 |
| An engagement page says **This screen failed to render** | A fault in the app, not the API: read the web server's log. Signed out, no access and API down each have their own screen (PB-152) |
| Engagements page shows Sign in / Couldn't load / empty, not cards | API down, 401, or 5xx — check step 2; failed HTTP is not sample data |
| Gap drawer shows only "missing function tag" lines | Both LLM paths failed — check `OPENROUTER_API_KEY` in root `.env` |
| `npm run test:e2e` fails at startup: "Another next dev server is already running" | Kill the manual dev server (PID printed in the error) |
| API 401 on every mutation | You started it with `OTS_AUTH_MODE=required` — send a Bearer token or restart without it |
| Keycloak realm 404 | First boot not finished or import failed — `docker logs ots-keycloak-1` |
