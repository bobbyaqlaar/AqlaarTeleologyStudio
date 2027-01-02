# Ontology-Teleology Studio — Operations Guide

**Audience:** Operators and admins who run, upgrade, and maintain OTS across its lifecycle.  
**Companion docs:** [SPECS.md](./SPECS.md) (architecture) · [UserManual.md](./UserManual.md) (day-to-day usage) · [PRODUCT_BACKLOG.md](./PRODUCT_BACKLOG.md) (open work)

---

## 1. Lifecycle overview

```
┌─────────────┐   ┌──────────────┐   ┌─────────────┐   ┌──────────────┐
│  Provision  │ → │  Bootstrap   │ → │  Operate    │ → │  Maintain    │
│  infra      │   │  data + API  │   │  workshops  │   │  standards   │
└─────────────┘   └──────────────┘   └─────────────┘   └──────────────┘
                                                                  │
                                                    ┌─────────────▼──────────┐
                                                    │  Verify / Export /     │
                                                    │  Retire engagements   │
                                                    └────────────────────────┘
```

| Phase | Goal | Primary tools |
|-------|------|---------------|
| **Provision** | Containers and credentials available | `docker compose`, `.env` |
| **Bootstrap** | Schema, baselines, API + web healthy | Alembic (auto), `ots-ingest` / `ots-industry-agent`, uvicorn, `npm run dev` |
| **Operate** | Consultants run engagements | Web :3001, agents via OpenRouter (tests: a local ollama model, no fallback — PB-124) |
| **Maintain** | Keep industry baselines current | `ots-industry-agent check\|sync` |
| **Verify** | Regression + compliance artefacts | Playwright, audit CSV, PDF export |
| **Retire** | Remove test/demo engagements | `DELETE /api/v1/engagements/{id}` |

---

## 2. Provision

### 2.1 Prerequisites

- Docker Desktop (or Docker Engine + Compose)
- Node.js 20+ and npm (web)
- Python 3.12+ and [uv](https://github.com/astral-sh/uv) (API + ingest)
- Repo clone with `ReferenceDocs/` and `data/` present

### 2.2 Environment file

Copy the template, then fill secrets locally (never commit `.env`):

```bash
cp .env.example .env
```

**Minimum for AI drafting:**

```bash
OPENROUTER_API_KEY=sk-or-...
# Optional Claude fallback
# ANTHROPIC_API_KEY=sk-ant-...
# OTS_LLM_MODEL=openrouter/auto
# OTS_LLM_FALLBACK_MODEL=claude-opus-4-8
```

**SSO (optional):**

```bash
OTS_OIDC_ISSUER=http://localhost:8081/realms/ots
# OTS_AUTH_MODE=optional   # or required
```

`OTS_AUTH_MODE=off` starts only when `ENVIRONMENT` is `dev`, `development`, `local`, `test`, or `testing`. Unset, `staging`, and `production` refuse to start. Local `.env` keeps `ENVIRONMENT=development`. The same list decides whether `OTS_LLM_PROVIDER=stub`, the e2e suite's fixed answers, may run (PB-129). The deploy jobs are **off** until you switch them on (PB-153): set the repository variable `DEPLOY_PRODUCTION_ENABLED` or `DEPLOY_STAGING_ENABLED` to `true` (GitHub › Settings › Secrets and variables › Actions › Variables; not on the environment, where the job cannot see it in time). Off, the run shows as *skipped*. On, every push to `main` (or `develop`) whose Python CI **and web CI** pass is deployed with the `DEPLOY_COMMAND` secret, and the job fails if that secret is unset. If the web CI failed, was cancelled, or has not passed within 15 minutes, the deploy fails at *Require the web CI to have passed* (PB-154): re-run the web CI until it is green, then re-run the deploy. No run reports a deploy that did not happen.

Keycloak realm import (`infra/keycloak/ots-realm.json`) must set `ots-web` attribute `use.refresh.tokens=true` so refresh tokens are issued. Refresh cookies keep SSO past the access-token TTL until the Keycloak session ends.

**Demo users keep their ids (PB-157).** The Keycloak container has no volume: a recreated one imports that file again. Each user there has a fixed `id`, which is the token's `sub`, so participant records and the audit trail still match the person. Add a person to the file, with an `id` of their own (`uuidgen | tr A-Z a-z`), and to `services/api/tests/test_realm_user_ids.py`; someone added only in the admin console is lost with the container. Do not change an id: that takes the person off their engagements. A container made before 2026-12-30 may hold other ids until it is recreated, so people signed in through it may need adding to their engagements once more.

**Live connectors (PB-001 — operator action when accounts exist):**

Until set, **Connect** on `/engagements/{id}/connectors` returns **503** with a server hint. Instance URL is entered in the UI; credentials stay in `.env`.

| Connector | Env vars | How to obtain |
|-----------|----------|---------------|
| Jira Cloud | `OTS_JIRA_EMAIL`, `OTS_JIRA_API_TOKEN` | Atlassian account email + [API token](https://id.atlassian.com/manage-profile/security/api-tokens) |
| Salesforce | `OTS_SF_CLIENT_ID`, `OTS_SF_CLIENT_SECRET` | Setup → App Manager → Connected App with OAuth **client credentials** enabled; use the consumer key/secret |

Restart the API process after editing `.env` so `python-dotenv` reloads.

### 2.3 Start infrastructure

```bash
cd /path/to/OTS
docker compose up -d postgres fuseki keycloak
```

| Service | Host port | Credentials |
|---------|-----------|-------------|
| Postgres | 5434 | `ots` / `ots` / db `ots` |
| Fuseki | 3030 | `admin` / `admin` |
| Keycloak | 8081 | admin console `admin` / `admin`; realm `ots` |

Wait ~30 s for Keycloak realm import. Sanity:

```bash
curl -s http://localhost:3030/$/ping
curl -s http://localhost:8081/realms/ots/.well-known/openid-configuration | head -c 80
docker exec "$(docker ps -qf name=postgres)" pg_isready -U ots
```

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
OTS_DATABASE_URL=postgresql+psycopg://<user>:<password>@localhost:5435/ots
```

(Container-to-container URL inside Compose stays `postgres:5432` — only the **host** publish port and host `OTS_DATABASE_URL` change.)

Fuseki (`3030`) / Keycloak (`8081`) use the same diagnose/remap pattern if another stack binds those ports.

### 2.4a Memory on an 8 GB machine (PB-130)

`docker-compose.yml` caps Fuseki's Java heap at `-Xmx1g` (the image's default,
`-Xmx4G`, is the whole Docker VM). CI's Fuseki uses the same value. Data models are
stored on disk since PB-155, so the heap no longer holds them: with all 17 thesauri
and 2,500 data models the container measured 600 and 1,019 MiB in two runs, and 1.62
GiB at the peak of a browser-suite run, against 2.2 to 2.6 GiB before (2026-12-28, `.agent-rfc/measurements/pb-155/`). Do not lower the cap without
measuring: with the in-memory dataset, 512m made a concurrent model call stall
Fuseki for ~19s (`.agent-rfc/measurements/pb-130/`), and nobody has measured less
than 1g with the stored one.

An OOM kill no longer loses data, but the container stays down until
`docker start ots-fuseki-1`.

With the local model (`qwen3:4b`, 3.2 GB resident) on an 8 GB machine, the
Docker VM is the other large term. Its size is a Docker Desktop setting
(**Settings › Resources › Memory**), not something this repository sets, and the
VM also serves every other project's containers. Measured with Fuseki capped:
Fuseki ≈ 1.1 GB, Postgres ≈ 0.1 GB, other projects' containers ≈ 0.6 GB.
Size the VM from `docker stats --no-stream` on your own machine.

### 2.5 One tenant

This deployment is one tenant. The name is `.agenticframework/tenant.yaml`: `tenant.id`, `tenant.name`, and `tenant.owner`. Engagements are clients inside that tenant. They are not other tenants. Hosting more than one tenant in this deployment is not this runbook.

The API process can still start when Postgres or Fuseki is down. It logs `postgres init failed` or `fuseki startup check failed` and keeps serving. That log means startup continued. It is not a healthy process, and it is not a `/health` result.

`GET /health` always runs `SELECT 1` and the Fuseki ping.

| HTTP | `status` | `postgres` | `fuseki` | Meaning |
|------|----------|------------|----------|---------|
| 200 | `ok` | `ok` | `true` | Both checks ran and passed |
| 200 | `degraded` | `ok` | `false` | Postgres answered. Fuseki did not. Not healthy |
| 503 | `down` | `down` | `true` or `false` | The Postgres check ran and failed |
| 503 | `not_measured` | anything else | `true` or `false` | The Postgres check did not return `ok` or `down`. Not healthy |

`curl -f` fails on 503. A 200 is healthy only when `status` is `ok`. `degraded` is Fuseki down with Postgres up. `not_measured` is not `ok`.

When Postgres is down, fix that database and read `/health` again. Routes that need it answer 500 while it is down. The process does not have to be restarted for the check to pass.

**Volumes (not shared across apps):** Compose names volumes as `<project>_postgres-data` (project defaults to the directory name, e.g. `ots_postgres-data`). Sibling repos get **their own** volumes. Do not assume one global `postgres-data`.

**Teardown safety:**

| Command | Effect |
|---------|--------|
| `docker compose stop postgres` (or `stop postgres fuseki keycloak`) | Frees host ports; **keeps** volumes |
| `docker compose down` | Removes containers/network for **this** project; volumes usually remain |
| `docker compose down -v` | **Deletes** this project’s volumes (OTS Postgres data wipe) — only when intentional |

Always run compose from the **OTS** repo root so the project name matches the stack you mean to change. See also §7 Retire / cleanup.

---

## 3. Bootstrap

### 3.1 API (must run from **repo root**)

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

On startup: Alembic migrates / stamps, seeds demo engagements if empty.

```bash
curl -s http://localhost:8000/health
# Healthy only when HTTP 200 and "status":"ok". See §2.5.
# Postgres down is HTTP 503 and "status":"down". That is not a startup warning.
```

### 3.2 Web

```bash
cd apps/web && npm install && npm run dev
# binds http://localhost:3001 (3000 reserved for AgenticFramework)
```

### 3.3 Reference data (first clone or after PDF updates)

**Generic + telecom (manual ingest):**

```bash
uv run ots-ingest parse-apqc
uv run ots-ingest parse-moda   # needs moda cache if re-crawling
uv run ots-ingest emit --industry generic --stream all
uv run ots-ingest emit --industry telecom --stream all
uv run ots-ingest validate
```

**Industry PCFs (agent — preferred for the 11 APQC industries):**

```bash
uv run ots-industry-agent list
uv run ots-industry-agent sync --all          # idempotent; writes manifest
uv run ots-industry-agent check               # exit non-zero on drift
# Optional: sharpen AGENT-GENERATED DRAFT mappings (needs OPENROUTER_API_KEY)
uv run ots-industry-agent sync --industry education --llm-refine --force
```

**Workshop seed thesauri (Schema.org / Dublin Core):**

```bash
uv run ots-industry-agent check-seeds         # exit 1 on dump drift / missing TTL
uv run ots-industry-agent sync-seeds          # refresh schema.ttl + dc.ttl + .seed_manifest.json
```

See `services/ingest/industry_agent/README.md`.

**Template packs (template component model — an engagement can clone one through the API; no screen reads it yet, PB-167):**

The packs are re-parsed from committed `ReferenceDocs`, with no ingest cache: generic PCF Excel, 11 industry PCF PDFs, and the APQC Telecom PCF PDF.

```bash
uv run ots-templates verify-baselines --all             # every generic/industry stream must equal data/baselines; telecom = not comparable; exit 1 on DIFF/missing
uv run ots-templates import-apqc --all --out-dir /tmp/packs   # write pack JSON (no DB)
uv run ots-templates import-apqc --all --load           # save to Postgres (schema must be migrated); identical re-runs report "unchanged"
uv run ots-templates import-apqc --industry retail --load --update   # replace a changed stored pack at its current version
uv run ots-templates draft-streams --industry telecom   # (re)draft the telecom APQC mapping; never overwrites a curated file
```

**Publishing a pack, and cloning it into an engagement (PB-140).** An imported pack is a draft, and a draft cannot be cloned. There is no screen or command for the decision; the person who has checked the licence records it in the pack file:

```bash
uv run ots-templates import-apqc --industry retail --out-dir /tmp/packs      # 1. write the pack file
# 2. in /tmp/packs/apqc-retail.json set  "status": "published"  and  "licenceVerifiedAt": "<date of the check>"
uv run ots-templates load /tmp/packs/apqc-retail.json                        # 3. store it; add --expected-version N if version N is stored
```

A consultant on the engagement then calls `POST /api/v1/engagements/{engagement}/packs/apqc-retail/clone`. A 409 lists every reason. `GET …/packs` shows what is cloned; `DELETE …/packs/{pack}` removes one, unless another cloned pack depends on it. Importing the pack again with `--load --update` makes it a draft again; clones already made stay as they are.

**Tracing:** set `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:6006/v1/traces` (the local Phoenix) and `ENVIRONMENT=development`. Every `ots-templates` command then exports `agent.template.*` spans. Without an endpoint the CLI prints `tracing: no OTLP endpoint configured — spans are NOT exported`. An unset `ENVIRONMENT` is treated as production by the runtime, which applies the strictest redaction.

Repairs of PCF rows whose parent the PDF parser missed are printed as warnings and recorded on the `PartOf` edge. All packs are `draft`, and the telecom stream mapping is an agent draft awaiting consultant review (PB-099/PB-100).

### Thesauri and templates in Fuseki (PB-155)

- **Thesauri follow their file.** Each is loaded when it is first needed, with the
  file's SHA-256 beside it. After a new `data/thesaurus/*.ttl` the next use loads it
  again; nothing has to be done by hand.
- **Templates do not.** A template is copied into an engagement's process when it is
  first opened, and belongs to that engagement from then on. A newer file changes
  only processes opened later. To replace one on purpose, and **lose what was added
  to it**, a consultant calls
  `POST /api/v1/ontology/{engagement}/{process}/initialize?force=true`.

### 3.4 Bootstrap checklist

- [ ] `GET /health` is HTTP 200 and `"status":"ok"` (§2.5). A startup log is not this check
- [ ] `GET /api/v1/ontology/baselines` lists expected industries
- [ ] Web opens at :3001 → `/engagements`
- [ ] Create engagement with a non-telecom industry (e.g. retail) → load O2C → BPMN renders

---

## 4. Operate (steady state)

Daily operator duties are thin; consultants use the UI ([UserManual.md](./UserManual.md)).

| Activity | Action |
|----------|--------|
| Keep stack up | Leave docker + API + web running; restart after reboot (§2–3) |
| LLM outages | Confirm `OPENROUTER_API_KEY`; gap analysis still returns heuristics |
| SSO issues | Keycloak up; web token proxy `/api/auth/token`; users `alex`/`jordan` |
| Fuseki UI spins | Authenticate admin/admin at :3030 |
| Port conflict web | OTS uses **3001**; do not bind OTS to 3000 |
| One Next.dev only | Stop other `npm run dev` in `apps/web` before Playwright |

### Cron runner — agent schedules

Use external cron to drive per-engagement agent schedules. Example (run every 15–60 minutes):

```bash
# call due-run endpoint
curl -X POST -H "X-OTS-Cron-Secret: $OTS_CRON_SECRET" http://localhost:8000/api/v1/agents/run-due
```

If `OTS_CRON_SECRET` unset in environment, `run-due` should return HTTP 503 (see spec).

---

## 5. Maintain — standards and profiles

### 5.1 Periodic industry sync

Schedule (cron / CI / routine):

```bash
uv run ots-industry-agent check || uv run ots-industry-agent sync
```

- Manifest: `data/baselines/.industry_manifest.json`
- Never overwrites human-curated `streams_*.yaml` lacking `AGENT-GENERATED DRAFT` marker
- Profiles: `data/profiles/{industry}.json` (+ `_default.json`)

### 5.2 Deeper generic baselines

Generic APQC baselines use `services/ingest/mapping/streams.yaml` (extra L2
prefixes + `max_level: 4` as of PB-013). To deepen further, edit prefixes /
`max_level`, then:

```bash
uv run ots-ingest emit --industry generic --stream all
uv run ots-ingest validate --industry generic
```

### 5.3 Database migrations

New revision (from repo conventions):

```bash
cd services/api
OTS_DATABASE_URL=postgresql+psycopg://<user>:<password>@localhost:5434/ots \
  uv run --with alembic --with sqlmodel --with "psycopg[binary]" \
  alembic revision --autogenerate -m "describe change"
# review, then restart API (runs upgrade head)
```

**Going back before `w170e7f8a9b0` (PB-108).** `alembic downgrade v160d6e7f8a9` drops the table `applications`:
owners, origins and dates are lost, so back up the database first. Steps keep their tags. The older app shows a
client's own application by its id (`app-…`). Upgrading again makes a new entry for each tag, named by that id.

**Going back before `x180f8a9b0c1` (PB-108).** `alembic downgrade w170e7f8a9b0` drops the column
`initiatives.applications`: what every initiative replaces or changes is lost, so back up the database first.
Upgrading again starts each one with an empty list.

**Going back before `y190a9b0c1d2` (PB-108).** `alembic downgrade x180f8a9b0c1` drops the table `platforms` and the
column `applications.platform_ids`: every platform, and what each application runs on, is lost, so back up the
database first. Upgrading again starts with no platform.

**Going back before `z200b0c1d2e3` (PB-109).** `alembic downgrade y190a9b0c1d2` drops the table `client_purposes`:
what every client's purpose says is lost, so back up the database first. Upgrading again starts with no purpose. Goals
and initiatives are not touched in either direction, but the older app knows four business values. What was said
about the three internal ones stays stored and is not shown on a goal; an initiative's card names it by its id
(`ix`, `risk`, `brand`), and it is lost when someone edits that initiative's effects there.

### 5.3a Data models: storage, backup, restore (PB-155)

Data models are in Fuseki's dataset `ots-tdb2`, on the volume `ots_fuseki-data`
(`/fuseki/databases/ots-tdb2`). They survive a restart, a crash and
`docker compose down`. **`docker compose down -v` deletes them.**

The commands below need the credentials from `.env` in the shell:

```bash
set -a; . ./.env; set +a
F=http://localhost:3030; AUTH="$FUSEKI_USER:$FUSEKI_PASSWORD"
count() { curl -s -u "$AUTH" -H 'Accept: text/csv' "$F/$1/query" \
  --data-urlencode 'query=SELECT (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s ?p ?o } }' | tail -1; }
```

**Back up.** Take the Postgres dump at the same time: a data model without its
engagement cannot be opened, and an engagement without its data model starts again
from the template.

```bash
curl -sf -u "$AUTH" -X POST "$F/\$/backup/ots-tdb2"
curl -s -u "$AUTH" "$F/\$/tasks"      # wait for "success" : true
docker exec ots-fuseki-1 ls -t /fuseki/backups
docker cp ots-fuseki-1:/fuseki/backups/<file>.nq.gz .   # off the volume it protects
docker exec ots-postgres-1 sh -c 'pg_dump -U "$POSTGRES_USER" -Fc ots' > ots.dump
```

Nothing schedules this, and Fuseki does not delete old files in `/fuseki/backups`.

**Restore** Fuseki. This **replaces every data model** with the ones in the file, so
back up first, and stop the API:

```bash
gunzip -t <file>.nq.gz                 # readable? check before deleting anything
curl -sf -u "$AUTH" -X DELETE "$F/\$/datasets/ots-tdb2"
curl -sf -u "$AUTH" -d 'dbName=ots-tdb2&dbType=tdb2' "$F/\$/datasets"
gunzip -c <file>.nq.gz | curl -sf -u "$AUTH" -H 'Content-Type: application/n-quads' \
  --data-binary @- "$F/ots-tdb2/data"  # prints the count it loaded
```

Loading into a dataset that still holds data merges the two, which is why it is
deleted first.

**Give space back.** Deleted and replaced graphs keep their disk space until this
runs. It keeps the data, and needs room for a second copy while it works:

```bash
curl -sf -u "$AUTH" -X POST "$F/\$/compact/ots-tdb2?deleteOld=true"
```

**Move from before PB-155.** The old dataset, `ots`, was in memory. A new machine
needs nothing: the API creates `ots-tdb2`. On an existing one, **before restarting
Fuseki** and with the API stopped:

```bash
curl -sf -u "$AUTH" -H 'Accept: application/n-quads' "$F/ots/data" -o ots.nq
curl -sf -u "$AUTH" -d 'dbName=ots-tdb2&dbType=tdb2' "$F/\$/datasets"
curl -sf -u "$AUTH" -H 'Content-Type: application/n-quads' --data-binary @ots.nq "$F/ots-tdb2/data"
count ots; count ots-tdb2              # must be equal
curl -sf -u "$AUTH" -X DELETE "$F/\$/datasets/ots"   # last, and only if they are
```

Remove `FUSEKI_DATASET=ots` from `.env` if it is there: it would select the old one.

**Engagements deleted while Fuseki was down.** The API clears their data models at
its next start, and logs `cleared graphs of deleted engagements`.

**Test runs** use their own datasets, `ots-test-<pid>` and `ots-e2e`, and their own
Postgres databases, `ots_test_<pid>` and `ots_e2e` (PB-163), and delete them. They never
open `ots`. A run that was killed leaves its database; the next run removes it. The
Postgres user needs `CREATEDB`, which the compose service's user has.

### 5.4 Auth mode promotion

| Mode | When |
|------|------|
| `off` / unset | Local demo without Keycloak |
| `optional` | Default with issuer — token preferred, anonymous allowed |
| `required` | Staging/prod-like — ActorDep routes (reads and writes) need Bearer JWT |

Restart API after changing `OTS_AUTH_MODE` / `OTS_OIDC_ISSUER`.

---

## 6. Verify

### 6.1 Automated E2E

```bash
# stop manual npm run dev in apps/web first
docker compose up -d postgres fuseki keycloak
cd apps/web && npm run test:e2e
```

Playwright starts all four webServer entries whichever project you select — default web and API, and the required-mode web and API for project `sso-required`. **Every one of those ports comes from `apps/web/config/endpoints.json`** (PB-118), not from `playwright.config.ts`: today **:3100** / **:8000** and **:3101** / **:8002**. The auth-required API moved off :8001 on 2026-12-09 because another project's container holds it and answers 404, which Playwright's readiness rule (`statusCode >= 200 && statusCode < 404`) reads as *absent*, aborting the whole run. If a port is taken, change the file, not the code. Specs: `consultant-flow`, `demo-script`, `sso-login`, `sso-required`, `reality-scoped-edit` (Reality panes + scoped PATCH 200/403); `sso-required` covers unauth required-mode UI reads before post-SSO success and **fails closed** if Keycloak is down. Keycloak remains required for SSO specs. An API already listening on **:8000** or **:8002** stops the run (PB-163): it would write to its own database, not the suite's.

`npm run test:e2e:production` is separate (`playwright.production.config.ts`, PB-152): it makes a production build in `.next-production`, starts it on `profiles.e2eProduction.web` (**:3102**) and answers it from the spec's own API on **:8003**. It needs no Docker service. It is the only test of what a visitor sees when the API answers 401, 403, 404 or 5xx, or is down, because Next.js hides server errors from the browser only in production.

### 6.2 Manual QA

See [manual-test-script.md](./manual-test-script.md).

### 6.3 Demo recording

The recording narrative stays local (`docs/DemoScript.md`, gitignored). Automated coverage is `e2e/demo-script.spec.ts` and `e2e/consultant-parallel-discovery.spec.ts`.

### 6.4 Compliance artefacts

| Artefact | How |
|----------|-----|
| Audit JSON | `GET /api/v1/audit/{engagementId}` |
| Audit CSV | UI `/audit` or `…/export.csv` |
| Summary PDF | UI **Download PDF** (Settings) or `GET …/export.pdf` |
| Handoff | Step 7: `GET …/handoff.pdf` (document pack) and `GET …/initiatives.csv` |

---

## 7. Retire / cleanup

```bash
# Via UI: engagement card delete with confirm
# Via API:
curl -X DELETE http://localhost:8000/api/v1/engagements/{id}
```

Deletes Postgres rows (including process-model tables) and related Fuseki graphs.

**Do not** run `docker compose down -v` unless you intend to wipe **this** project’s volumes (see §2.4). Sibling apps on the same host use separate Compose projects/volumes; they only collide on host ports.

Stop stack:

```bash
# leave data volumes
docker compose stop postgres fuseki keycloak
# or full teardown (destructive to containers, volumes depend on compose flags)
docker compose down
```

---

## 8. Incident quick reference

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Ontology unavailable | Fuseki/API down | `docker compose up -d fuseki`; restart API. Data models are stored and come back (§5.3a) |
| Postgres port bind fails | Another stack published host `5434` | See §2.4 — stop other Postgres or remap OTS port + `OTS_DATABASE_URL` |
| Changes vanish on reload | API offline → Couldn't load / write error | Start API from repo root |
| Drafting buttons fail: *The AI model is unavailable* | Missing key, no credit, or the provider is down. The API log says why for each provider: search for `no model answered` | Set `.env` or add credit, restart API |
| *The change was saved, but it could not be written to the audit trail* | Postgres did not take the entry; Fuseki has the change (PB-175) | Search the API log for `Not in the audit trail`: the line has the whole entry. Fix Postgres first |
| Drafting takes minutes, other pages crawl | `OTS_LLM_PROVIDER=ollama` — a local model, measured 206.2s for `draft-initiatives` and 79.0s for `gaps/analyze`, and an unrelated `GET …/progress` took 40.8s while one was in flight | Expected under that provider; it is set for the **API suite**, not dev. Unset it to use the hosted chain. The concurrency defect is **PB-130** |
| API exits at startup: `OTS_LLM_PROVIDER='…' is not one of hosted, ollama, stub` | A misspelled provider. Until PB-129 this silently used the hosted, billed chain | Correct the value, or unset it for the hosted chain |
| API exits at startup: `OTS_LLM_PROVIDER=stub is refused when ENVIRONMENT is …` | The e2e suite's stub is selected in staging or production, or `ENVIRONMENT` is unset (PB-129) | Unset `OTS_LLM_PROVIDER`. Do not set `ENVIRONMENT` to a dev profile to get past it: that also allows `OTS_AUTH_MODE=off` |
| Drafts read `[stub] …` or show `(stub)` | This API runs with `OTS_LLM_PROVIDER=stub`: fixed text, no model | Unset it and restart the API. Discard the drafts |
| Promote / Map looks dead | A slow write; the control shows *Promoting…* / *Mapping…* and a banner appears at 8s | Wait, then reload the graph. The write often lands (PB-125) |
| Demote offered on a concept nobody promoted | An API older than PB-127, which sends no `promotedConcepts` | Row reads *Seed state unknown*; update the API |
| Initiatives 409 | &lt;2 streams loaded | Load second baseline |
| E2E "Another next dev" | Two Next processes | Kill PID shown; re-run |
| API silent fail | `cd services/api && uv run` | Run uvicorn with `--app-dir services/api` from **root** |
| Education / industry stream drift | Curated YAML out of date vs PCF | Edit `streams_{slug}.yaml` (no `AGENT-GENERATED DRAFT`); `ots-industry-agent sync --industry {slug} --force` |

---

## 9. Document governance

| Document | Role |
|----------|------|
| [README.md](../README.md) | Product introduction |
| [SPECS.md](./SPECS.md) | Formal architecture specification |
| [UserManual.md](./UserManual.md) | Usage + command reference |
| [OPERATIONS.md](./OPERATIONS.md) | This file — lifecycle procedures |
| [PRODUCT_BACKLOG.md](./PRODUCT_BACKLOG.md) | Open backlog items |
| [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md) | Completed backlog items |
| Playwright `e2e/consultant-parallel-discovery.spec.ts` | Consultant discovery demo (value stream, ontology, teleology) |

**Backlog rule:** When an item in [PRODUCT_BACKLOG.md](./PRODUCT_BACKLOG.md) is finished, move it to [PRODUCT_ARCHIVE.md](./PRODUCT_ARCHIVE.md) (do not leave completed work in the open backlog).
