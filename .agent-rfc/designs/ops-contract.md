---
status: done
scope:
  - .github/workflows/cd-staging.yml
  - .github/workflows/cd-production.yml
  - .github/workflows/eval-security.yml
  - .github/workflows/eval-scorecard.yml
  - .github/workflows/eval-fairness.yml
  - .github/workflows/eval-hallucination.yml
  - .github/workflows/agentsmith-gates.yml
  - .agenticframework/providers.json
  - .agenticframework/tenant.yaml
  - .cursorrules
---
# Ops records by the Ops contract (AgentSmith 2.4.0, contract/ops/v1)

A governance-only change: how AgentSmith governs this repository. Nothing of its core function changes,
and the core stays frozen. AgentSmith 2.4.0 publishes the Ops contract: a tenant sends its run status,
dead letters and settings to the portal, authenticated by an Ops token the portal issued to the app,
and the portal signs replays back with a key it issued. The owner asked for the move on 2026-10-13.

## Problem

Measured on `main`, 2026-10-13:

- **Both CD jobs run AgentSmith's retired history sync by path.** They run
  `python3 scripts/sync-portal-history.py`, the vendored copy, with the shared `OPS_PORTAL_SYNC_TOKEN`
  that every tenant holds. 2.4.0 deprecates that token and its route. The route no longer stores a
  replay URL or key, and a holder of the token can add run records under any tenant.
- **That step sends nothing of this repository's.** `.agent-history.log` is gitignored, so CD has none
  to send. `tenant.yaml` declares no budget cap and no replay webhook.
- **Production CD promotes Phoenix annotations into the golden dataset and opens a PR with them.** It
  runs the vendored `sync-ui-feedback.py`, which is why the job holds `contents: write` and
  `pull-requests: write`. 2.4.0 removed the step from its templates: promoting feedback into a dataset
  is an evals-data feature, now on AgentSmith's backlog, not a deploy step.
- **No AgentSmith worker runs here.** The committed application imports nothing from the vendored
  `runtime/`, so nothing would report run status or dead letters by itself. What the contract asks of
  this repository is its settings, sent from CI.

## Approach

- **Settings by the contract.** In both CD jobs, the history step becomes `agentsmith ops settings`
  (from the provider's setup step, already first in each job). It authenticates with `OPS_PORTAL_URL`
  and this app's own Ops token, `OPS_PORTAL_TOKEN`.
  - Until the owner issues the token in the portal (Administration › Apps) and sets it on the
    environment, the command sends nothing and says so.
  - Once set, a refusal fails the deploy job (400, 401, a redirect: configuration), while an outage
    only warns.
  - What it sends is what `tenant.yaml` declares, today nothing beyond the message itself. A budget
    cap or replay webhook declared later goes the same way.
- **The Phoenix-feedback and fixture-PR steps go** from `cd-production.yml`, and the job drops to
  `contents: read`. `packages: write` stays for the image push.
- **One release everywhere:**
  - the setup step `@v2.4.0` in every workflow and in `providers.json`;
  - `framework.version: "2.4.0"`;
  - the rule files re-rendered, since the provider renders the header from that version.

**Not done, and why:**
- **No `agentsmith sync`.** Between 2.3.0 and 2.4.0 no hook or rule template changed, and a sync
  writes only what moved.
- **The vendored `scripts/sync-portal-history.py` and `scripts/sync-ui-feedback.py` stay.** Nothing in
  CI calls them after this, but the vendored `scripts/` and `runtime/` leave together when vendoring is
  retired (C9).
- **Secrets are the owner's.** `OPS_PORTAL_TOKEN` is issued in the portal and set on the staging and
  production environments. `OPS_PORTAL_SYNC_TOKEN` can be deleted from them once this is merged.

## Pillars

- P1 applies — `.agent-rfc/designs/ops-contract.md` records the measured coupling before the change.
- P2 n/a — no code; workflows and declarations.
- P3 n/a — no traced code changes.
- P4 applies — `.github/workflows/cd-staging.yml` and `cd-production.yml` run the provider's settings sender, which fails on a refusal; AgentSmith's `ops_contract` tests and its conformance hold the sender.
- P7 n/a — no application code.
- P8 applies — `.github/workflows/cd-production.yml` and `cd-staging.yml` send this repository's Ops records over the contract's one ingest, authenticated by the app's own token.
- P9 n/a — no orchestration.
- P10 n/a — no routing change.
- P11 n/a — no untrusted input.
- P12 applies — `.github/workflows/cd-staging.yml` and `cd-production.yml` read the app's own `OPS_PORTAL_TOKEN` in place of the token every tenant shares; no secret is committed, and the replay key is never in `tenant.yaml`.
- P13 applies — `.github/workflows/cd-production.yml` drops `contents: write` and `pull-requests: write` with the only step that used them.
- P14 n/a — no fixture or baseline changes; the golden dataset is no longer written by CD.
- P15 applies — `.github/workflows/cd-staging.yml` says what the settings step does without a token: it sends nothing and says so.
- P16 applies — `.github/workflows/cd-staging.yml` keeps deploying with no Ops token set; setting the token turns the step on without another change.

## Deviations

none

## Dependencies

none

## Levers

- `implemented-not-invoked` — the history step sent nothing of this repository's; it goes.
- `no-redundant-artifacts` — production CD drops the write scopes with the step that held them.
- `channel-precedence` — the app's own Ops token decides whose records these are, not a token every tenant holds.
