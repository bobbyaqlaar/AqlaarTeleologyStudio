# Review — security-contract

Design: `.agent-rfc/designs/security-contract.md`

## Pass 1 — findings: 3

Found while building, each checked before it was changed.

- **The setup step mid-job would have switched the job's Python.** The provider's setup action runs
  its own `setup-python` (3.12). Placed just before the CD redaction step, it would have put 3.12 —
  without the job's packages — on `PATH` for the steps after it, including the portal history sync.
  It now runs right after checkout, before the job's own `setup-python` 3.11, which wins for the job's
  steps; the `agentsmith` wrapper keeps its absolute path to the provider's interpreter. Nothing later
  in either job reads `AGENTSMITH_DIR` or `AGENTSMITH_PYTHON`.
- **Inserting it split the checkout step's `with:` block** (`fetch-depth: 0` follows the token);
  re-placed after the whole step, and both files parse.
- **The rule files drifted on the version move.** The provider renders `.cursorrules`' header from
  `tenant.yaml`'s `framework.version`; moving it to 2.3.0 left one rule file drifted, which CI's rules
  check fails. Re-rendered: one line, the header; 11 current. (Sync's not refreshing it is on
  AgentSmith's backlog.)

## Pass 2 — findings: 0

`eval-security.yml` asks the declared provider through the setup step and uploads the evidence, with
no `strict` input left and its caller passing none; both CD redaction steps ask `security redaction`
for their profile and answer not applicable, by declaration; every setup reference and
`providers.json` name v2.3.0; `fixtures/security/` goes and nothing that runs reads it; no file of
the frozen core is touched.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] n/a — workflows and declarations
Group 2 · Quality / safety            [x] checked — the provider's check against this branch fails only SEC-RISK-001 and SEC-AGENCY-001, as measured on main; redaction answers not applicable for both profiles; MODERATION_HOOK=required in the environment changes nothing
Group 3 · Architecture / hygiene      [x] checked — one framework release everywhere; the vendored security fixtures leave with their last reader
Group 4 · Process                     [x] checked — design before the change; sync in its own vouched commit with the vendored refresh left out; governance only, the frozen core untouched
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — the security job stays red for the two controls that are this repository's content, not wiring; nothing is relabelled to make it green
Group 7 · Auth & session integrity    [x] n/a — no credential handling changes

Tests added/updated:      none — the provider is held by AgentSmith's security_contract tests
Mutation-checked:          n/a here — AgentSmith's security_contract suite 11/11
Gates run:                 process-gate security check (fail: SEC-RISK-001, SEC-AGENCY-001 only); security redaction staging and production (not applicable); rules check (11 current); declared-contract (3); the four workflows parse
```
