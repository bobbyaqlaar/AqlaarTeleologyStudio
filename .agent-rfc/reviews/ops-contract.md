# Review — ops-contract

Design: `.agent-rfc/designs/ops-contract.md`

## Pass 1 — findings: 1

- **A refused settings message would have rolled back a good production deploy** (`failure-mode-visibility`).
  - The settings step first replaced the history step where it stood: after the deploy, before the smoke test.
  - Production's last step, "Rollback on smoke failure", runs on `failure()`, so a portal refusal (a mistyped Ops token)
    would have failed the job and run `ROLLBACK_COMMAND` on a deploy that was fine.
  - Staging's last step would have announced "smoke test failed below 0.75" for the same cause.

  The old history step could not do this: it skipped silently. **Fix:** the settings step is now each job's last step,
  after the failure handling. It runs only once the deploy and smoke test passed, and a refusal turns the job red
  without a rollback or a misleading notice. The step's comment says why it is last.

## Pass 2 — findings: 0

Checked over the branch:
- Both CD jobs end with `agentsmith ops settings` under `OPS_PORTAL_URL` and `OPS_PORTAL_TOKEN`. No step left reads
  `OPS_PORTAL_SYNC_TOKEN`, `sync-portal-history.py` or `sync-ui-feedback.py`.
- The `agentsmith` the step runs comes from the provider's setup step, first in each job. Its wrapper holds the provider's
  interpreter by absolute path, so the job's later `setup-python` 3.11 does not displace it. The provider's environment
  carries pydantic, httpx and pyyaml (`scripts/requirements-gate.txt` at v2.4.0).
- Production drops `contents: write` and `pull-requests: write` with the fixture-PR step, their only user. Neither
  composite action left in the job pushes, comments or opens anything. `packages: write` stays for the image push.
- Every setup reference and `providers.json` name v2.4.0, and `framework.version` is `2.4.0`.
- No file of the frozen core is touched, and the vendored `scripts/` are left for C9.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] n/a — workflows and declarations
Group 2 · Quality / safety            [x] checked — `agentsmith ops settings` at v2.4.0, run in this checkout against a stub portal: no token → nothing sent, exit 0; 200 → stored, exit 0, the message `{schema: 1, kind: settings}` to /api/ops/ingest with a Bearer token; 401 → exit 1 naming the fix; 307 → not followed, exit 1
Group 3 · Architecture / hygiene      [x] checked — one framework release everywhere; the deploy job's write scopes leave with the step that held them
Group 4 · Process                     [x] checked — design before the change; no sync needed (no hook or rule template moved between 2.3.0 and 2.4.0); governance only, the frozen core untouched
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — a portal refusal fails the job as configuration and never reads as a smoke failure or triggers a rollback; without a token the step says it sent nothing
Group 7 · Auth & session integrity    [x] checked — the app's own Ops token replaces the token every tenant shares; no secret committed; the replay key stays the portal's

Tests added/updated:      none — the sender is held by AgentSmith's ops_contract tests and conformance
Mutation-checked:          n/a here — AgentSmith's ops_contract suite 7/7
Gates run:                 rules check at v2.4.0 (11 current, after the header re-render); the stub-portal runs above; all workflows and providers.json parse
```
