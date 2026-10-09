# Review — evals-contract

Design: `.agent-rfc/designs/evals-contract.md`

## Pass 1 — findings: 4

Found while building, each checked against `main` before it was changed.

- **The eval jobs had never graded.** Read from the CI log of 39e594c: the judge was AgentSmith's
  default `falcon3:3b`, unreachable in CI ("connection refused" on every case), and the data was
  AgentSmith's seed cases — the golden outputs written by AgentSmith's code-generation pipeline, the
  fairness and hallucination cases its base fixtures. Every green run was NO VERDICT. Taken to the
  owner, who chose (2026-10-09) to declare the suites a warning rather than fail them or declare no
  evals.
- **The provider's CI setup step could not have graded a suite here either.** It installed only the
  gate's packages, and the judge needs `httpx`: AgentSmith's evals conformance suite in that
  environment scored 8/17, every judged case `no_verdict`. With the `no_verdict: warn` this change
  declares, a provider that could never call a judge would have read as one out of quota once this
  repository had data. Fixed in AgentSmith (`setup-evals-provider`, released as 2.2.3); every pin here
  moves to 2.2.3.
- **With the warning maps declared, the launcher read this repository as gate contract 1** — its
  `sed` read kept another port's `"contract"` — and the first commit of this change was refused by
  the vendored `process_gate.py`, too old to know `sweep`. Fixed in AgentSmith's launcher
  (`launcher-reads-declaration`, in 2.2.3); a second sync (2.2.3) brings it here, and the
  declaration with its maps now reads as contract 3.
- **The sync staged a vendored refresh it does not vouch for** — 116 paths under `scripts/`,
  `runtime/` and `fixtures/`, and `tenant.yaml` — on top of the three files it wrote. Reverted before
  its commit, as at 2.1.0 (AgentSmith backlog, open); the sync commit holds only the launcher, the
  declaration and the manifest.

## Pass 2 — findings: 2

- **The pin move drifted a rule file**, found by this pull request's own CI: the rules check against
  the 2.2.3 provider denied `.cursorrules`, whose header names the provider's version (v2.1.0 → v2.2.3).
  Neither sync refreshed it. Rendered again with `agentsmith rules render --write` at 2.2.3 — one
  line, its own commit — and the check reads 11 of 11 current.
- **The design still named 2.2.2** from its first draft, before 2.2.3 was cut — its title, the setup
  step and the release line. Corrected to the pins the change carries.

## Pass 3 — findings: 0

Each eval workflow parses, keeps its job id and name — so the check names the callers in
`ci-python-fastapi.yml` produce are unchanged — and the fairness job keeps its inputs and opt-in
`continue-on-error`. `providers.json` validates under AgentSmith's evals v1 and gate v3 schemas. Run
through `.githooks/process-gate evals run` in the setup step's environment (gate packages plus
`httpx`): golden, fairness and hallucination each answer `not_gradable` and warn, as declared, exit 0.
No repository variable or secret set the removed environment bars; the provider's defaults (0.80,
0.05) are the values they always held.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked — three workflows of one shape, each calling the launcher the sync wrote
Group 2 · Quality / safety            [x] checked — each suite through the launcher in CI's environment; a fail or no answer is red
Group 3 · Architecture / hygiene      [x] checked — CI runs no vendored framework script for the evals; one release everywhere (2.2.3)
Group 4 · Process                     [x] checked — design before the change; owner's decision recorded; sync in its own vouched commit
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — a green that meant "never graded" is now a warning that says so, by declaration
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session; keys passed by secret name

Tests added/updated:      none — the launcher's mapping is held by AgentSmith's evals contract tests
Mutation-checked:          n/a — configuration; AgentSmith's evals_contract suite 11/11 covers provider and launcher
Fixtures re-pinned:        .cursorrules, rendered by the 2.2.3 rules provider
Gates run locally:         the three suites through the 2.2.3 launcher; declared-contract reads 3 with the
                          maps; agentsmith rules check (11 current); providers.json against both schemas;
                          workflow YAML parse; the gate's ci event over this branch before pushing
Declared gaps:             no eval dataset of this repository's own yet (core frozen) — declared as
                          warnings in providers.json; eval-security.yml still calls vendored scripts (C7)
```
