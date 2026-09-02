# OTS — Demo Recording Script

**Purpose:** 6–8 minute product demo of a **consultant at an enterprise** discovering three things in one engagement, in parallel:

1. **Value stream** — how work actually runs (process map).
2. **Ontology** — what the words and classes mean.
3. **Teleology** — what “good” looks like (goals, gaps, ambitions).

Those are not three projects. They are three notebooks on the same workshop table.

**Validated by:** `apps/web/e2e/demo-script.spec.ts` (same click path against the live stack).

**Before recording:** Complete [UserManual §1](./UserManual.md#1-starting-the-system-admin). `GET /health` must be OK. Set `OPENROUTER_API_KEY` for AI moments. A down API shows **Couldn't load** or a write error — not sample cards.

---

## Story (hold this while you click)

You are **Alex**, consultant. Client: **Globex Telecom**. The CIO asked:

> “When a customer orders, what happens, what does ‘order’ mean in our model, and what would a 30% faster cycle actually require?”

Answer those three in one sitting. Load **Order to Cash** as the spine. Keep **Procure to Pay** loaded so later initiatives can span streams. Process, ontology, and teleology stay open in the journey sidebar — you will hop, not finish one then start the next.

---

## Pre-flight (off-camera, 5 min)

```bash
# Terminal 1
docker compose up -d postgres fuseki keycloak

# Terminal 2 — repo root
OTS_DATABASE_URL=postgresql+psycopg://ots:ots@localhost:5434/ots \
FUSEKI_URL=http://localhost:3030 \
OTS_BASELINE_DIR=data/baselines OTS_THESAURUS_DIR=data/thesaurus \
uv run --with fastapi --with "uvicorn[standard]" --with sqlmodel \
  --with "psycopg[binary]" --with python-dotenv --with httpx \
  --with alembic --with reportlab --with "pyjwt[crypto]" \
  python -m uvicorn main:app --app-dir services/api --port 8000

# Terminal 3
cd apps/web && npm run dev
```

- Browser: http://localhost:3001 — zoom 100%, dark mode (default), hide bookmarks bar.
- Close other tabs. Only one `next dev` instance.
- Optional: sign in as **alex** / **alex** via SSO (“Alex Morgan”).

---

## Scene 1 — Hook (0:00–0:25)

**Say:**

> “Transformation fails when the process map, the data model, and the goals live in three decks. A consultant discovers all three in one engagement — value stream, ontology, teleology — and AI drafts while the team verifies.”

**Show:** Engagements list. Pan sidebar: Streams, Process, Ontology, Teleology, Reality ↔ Objectives, Alignment, Workshop.

---

## Scene 2 — Sit with the client (0:25–0:50)

**Do:**

1. **New engagement**.
2. Name: `Globex Digital Transformation`.
3. Client: `Globex Telecom`.
4. Industry: **Telecom (TM Forum eTOM)**.
5. **Create and open streams**.

**Say:**

> “Industry baseline first — eTOM names the streams the way telecom stakeholders already speak. Five value streams; we will live in Order to Cash and keep Procure to Pay loaded for the roadmap.”

**Show:** O2C, P2P, C2M, H2R, T2R cards.

---

## Scene 3 — Open the spine (0:50–1:20)

**Do:**

1. **O2C · Order to Cash** → **Load baseline**. Wait for **Loaded**.
2. **P2P · Procure to Pay** → **Load baseline** (needed for initiatives later).
3. On O2C, **Edit process**.

**Say:**

> “The value stream is the spine. Process, ontology, and teleology all hang off this loaded baseline — not a blank canvas.”

**Show:** Process workspace. Default **Steps**. Switch to **BPMN diagram** so the eTOM canvas is visible.

---

## Scene 4 — Parallel discovery (1:20–4:00)

Work the three tracks as one consultant. Recording is still one cursor; the story is concurrent. Live validation opens the three notebooks as concurrent browser pages (`e2e/consultant-parallel-discovery.spec.ts`).

### Track A — Value stream (process)

**Do:**

1. Stay on **BPMN diagram**.
2. In **Process steps**, click **Develop Sales Proposal** (or first sales task).
3. **Function unit** → **Sales**.
4. **Systems** → Add **Salesforce**.
5. Open **Gap suggestions** — one LLM line if the key is set.

**Say:**

> “Value stream discovery: every step gets an enterprise function and a system. That tag is what later joins ontology classes and teleology goals.”

### Track B — Ontology

**Do:**

1. Sidebar **Ontology (OWL)** (or **Ontology** from the process page).
2. Wait for graph + class tree.
3. **Thesaurus** → search `order` → **Map** on a hit.

**Say:**

> “Ontology discovery: Fuseki is live SPARQL, not a slide. Mapping ‘order’ to the thesaurus is how IT and the business share one word.”

### Track C — Teleology

**Do:**

1. **Continue to teleology** (or sidebar Teleology).
2. Add goal: `Cut order cycle time by 30%` → Enter.
3. **Save row** → **Submit for review**.

**Say:**

> “Teleology discovery: what good looks like, on the same stream we just mapped. Goals go to stakeholders; the consultant does not pretend the save worked if the API is down.”

**Show:** Goal listed; status *in review*.

---

## Scene 5 — Put the three together (4:00–5:00)

**Do:**

1. Sidebar **Reality ↔ Objectives**.
2. Point at Baseline | Enterprise reality | Objectives.
3. Click the goal — reality steps highlight when linked.
4. **Ask** rail: **Focus** once, then **Exit focus**.
5. Sidebar **Workshop mode** — welcome slide, **Next** to Order to Cash intro, **Parking lot** one note, **Exit**.

**Say:**

> “This is the interview canvas: industry template versus what Globex runs versus the goal we captured. Workshop is the same three artefacts on a facilitator screen.”

---

## Scene 6 — Roadmap and sign-off (5:00–6:30)

**Do:**

1. **Alignment** → heatmap cell → **Bridge gaps with AI**.
2. **Initiatives** → **Draft initiatives with AI** (needs the second loaded stream).
3. **Review** → role **Stakeholder** → **Approve** on **O2C stream teleology** → back to **Consultant**.
4. **Overview** → **Download PDF** → **View audit trail**.

**Say:**

> “Alignment is scored from tagged process, ontology evidence, and teleology — not a vibe. Stakeholders approve in their function scope. Every mutation is in the audit trail.”

---

## Scene 7 — Close (6:30–6:50)

**Say:**

> “One consultant, one engagement: value stream, ontology, and teleology discovered together — draft, verify, approve.”

**Show:** Dashboard or engagements list.

---

## If something fails on camera

| What you see | What to say |
|--------------|-------------|
| **Couldn't load** / Sign in | “The API is down or we are unsigned — this is not an empty client list.” |
| Write error, canvas unchanged | “The save did not land. We do not leave a fake baseline-loaded badge.” |
| Gap drawer only heuristics | “OpenRouter key missing; heuristics still run.” |
| Initiatives 409 | “Load a second stream — we already loaded P2P for that.” |

---

## Optional B-roll

| Shot | Where |
|------|--------|
| Fuseki | http://localhost:3030 dataset `ots` (admin/admin) |
| Health | http://localhost:8000/health |
| SSO | Sign in alex / alex |
| Connectors | `/engagements/{id}/connectors` (503 until PB-001 creds) |

---

## Recording tips

- Pause 2s after each AI button.
- 1920×1080; browser window only.
- Hop sidebar **Process → Ontology → Teleology** once after Scene 4 so the parallel story is visible, even though clicks are serial.

---

## Automated validation

Recording path (serial clicks, full sign-off):

```bash
cd apps/web && npm run test:e2e -- e2e/demo-script.spec.ts
```

Parallel discovery (three pages at once after load — value stream, ontology, teleology):

```bash
cd apps/web && npm run test:e2e -- e2e/consultant-parallel-discovery.spec.ts
```

Also: `consultant-flow.spec.ts`, `sso-login.spec.ts`. Playwright `sso-required` fails closed if Keycloak is down.

---

## Short cut (skip create/load)

Pre-seeded **Acme Corp** (`eng-acme-001`) if your API still seeds it:

| Track | URL |
|-------|-----|
| Value stream | `/engagements/eng-acme-001/streams/o2c/process` |
| Ontology | `/engagements/eng-acme-001/streams/o2c/ontology` |
| Teleology | `/engagements/eng-acme-001/teleology` |
| Workshop | `/engagements/eng-acme-001/workshop` |

---

## Related documents

- [SPECS.md](./SPECS.md) — architecture
- [UserManual.md](./UserManual.md) — usage
- [OPERATIONS.md](./OPERATIONS.md) — stack
- [manual-test-script.md](./manual-test-script.md) — full hand verification
