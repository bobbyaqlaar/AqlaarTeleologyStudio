# Review — governance enforcement, OTS tenant side

Design: `.agent-rfc/designs/governance-enforcement-tenant.md`. Framework design and review:
AgentSmith `.agent-rfc/designs/governance-enforcement.md` / `.agent-rfc/reviews/governance-enforcement.md`.

Reviewed against this repo's `docs/review-levers.md` (every lever, every pass) and AgentSmith's `validation-checklist.md`.

## T1 — the rules source, the registry, and the gate the other IDEs will call

**Built evidence (2026-09-16):**

- **Vendored, not hand-copied.** `scripts/{process_gate,gate_models,gate_tracing,generate-ide-config}.py`,
  `scripts/requirements-gate.txt`, `.githooks/{process-gate,commit-msg}` and `templates/{agent-rules.yaml,governance.json}`
  are byte-identical to the framework checkout (`diff` on each, all "same"). `scripts/ruff.toml` lists the two new
  vendored modules, so this repo's lint leaves them to AgentSmith.
- **The hand-edited rule files are generated again.** What was tenant-specific prose in `CLAUDE.md` is now
  `extends.rules_extra` / `extends.test_command` / `extends.session_start` in
  `.agenticframework/process-gates.json`, rendered into `.cursorrules`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`,
  `.github/copilot-instructions.md` and the six Antigravity skill files.
  `generate-ide-config.py --check-only` reports 11 files matching; `--registry --check-only` matches too.
- **The gate runs here.** `process_gate.py session-start` in this repo prints the pillar list, this repo's own
  session-start lines, the active designs — and marks the incomplete one — plus the honest span state
  ("NOT exported (no OTLP endpoint) — N batches spooled").
- **The gate blocks here.** With `T-D1` unapproved, `process_gate.py stop` refuses the eleven gated files in this
  change: the design that covers them is incomplete until the owner approves the deviation in a terminal. That is
  the requirement working, not a defect, and it is why this slice is not finished.

## Pass 1 — findings: 3

**Group 6**

- `ambiguous-signals` — **finding:** session start listed every active design by name, including one that unlocks
  nothing because a pillar is unanswered or a deviation unapproved. An agent reading that list would take the
  design as in force. Fixed in the framework (`process_gate.py` marks them "INCOMPLETE, unlocks nothing: <reason>"),
  tested there, and re-vendored here.

**Group 2**

- `environment-parity` — **finding:** CI runs `generate-ide-config.py --check-only` with no arguments, so it
  generated `Owner: unknown@unknown` and a git-remote project name, which no developer's run would reproduce: the
  drift check could only ever pass on a placeholder. The generator now falls back to this repo's own
  `.agenticframework/tenant.yaml` (`tenant.name`, `tenant.owner`, `framework.version`). Fixed upstream with a test.

**Group 3**

- `docs-match-behaviour` — **finding:** the first regeneration put a literal `\n` in the Test Command block,
  because the tenant's `test_command` was written with an escaped newline. Corrected; the block now shows the two
  real commands and the note that a bare root `pytest` collection-fails.

Other levers in Groups 1–4 and 6: OK. Groups 5 and 7: n/a — no screen, no session.

## Pass 2 — findings: 1

- `declared-vs-enforced` — **finding:** `templates/governance.json` is generated, gated and committed, but nothing
  in this repo checked it against `templates/agent-rules.yaml`: a hand-edited registry would have let the gate
  enforce rules the IDE files never state. The CI drift step now runs `--registry --check-only` as well as the
  rule-file check.

Every other lever re-checked over the final tree: OK.

## Pass 3 — findings: 0

- Every lever again over the whole change: the vendored files (byte-identical), the config, the regenerated rule
  files, the CI steps, the pillar sections added to the three template designs, and this record.
- `no-copy-paste` / `two-owners-two-cadences`: nothing framework-owned was edited here; the two fixes found in this
  pass were made in AgentSmith and re-vendored.
- `backlog-discipline`: the two non-blocking CI steps and the red `main` stay open as PB-050 / PB-101 and step T3,
  not quietly fixed here.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      n/a in this repo — the mechanisms are the framework's and are tested
                          there (test_process_gate.py +13, test_generate_ide_config_governance.py 10,
                          test_gate_models.py 35, test_gate_tracing.py 7, test_cli_approve.py 5)
Mutation-checked:          yes — in the framework: pillar answers not required, approval channel
                          widened, launcher accepting exit 3, approval reading stdin; each reverted
Fixtures re-pinned:        yes — templates/governance.json and every generated rule file regenerated
                          from agent-rules.yaml; no application fixture touched
Gates run locally:         diff of every vendored file against the framework; generate-ide-config
                          --check-only and --registry --check-only; process_gate.py session-start
                          and stop in this repo. No application code changed, so the API and web
                          suites are unaffected by this slice.
Declared gaps:             (1) T-D1 is not yet approved in a terminal, so this slice is BLOCKED by
                              its own gate and must not be committed until the owner runs
                              `agentsmith approve`;
                          (2) the IDE drift and verify_system CI steps are still continue-on-error,
                              and main is red for PB-050 / PB-101 — step T3 makes them blocking
                              after those are fixed;
                          (3) only Claude Code's hooks call the gate here; Cursor, Antigravity,
                              Copilot, Gemini and Codex configs are step T2 (framework G2);
                          (4) the knowledge graph is still untracked and its freshness unchecked —
                              step T4.
```
