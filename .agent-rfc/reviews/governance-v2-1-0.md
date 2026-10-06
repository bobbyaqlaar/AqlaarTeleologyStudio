# Review — governance-v2-1-0

Design: `.agent-rfc/designs/governance-v2-1-0.md`

## Pass 1 — findings: 3

Found while building, each checked against `main` before it was changed.

- **The rendered owner was `unknown@unknown`.** The rule files named the owner only because a
  generator had been passed it; `tenant.yaml` on `main` declares none (the owner line exists only in
  the uncommitted work). Declared.
- **A whole-file render would have deleted this repository's own notes** from five rule files —
  where design records live, the two test surfaces. Moved into `extends` (`rules_extra`,
  `test_command`), so the provider renders them into every instructions file.
- **A note cited backlog item PB-104**, which exists only in the uncommitted backlog, not on `main`.
  Reworded without the reference.

## Pass 2 — findings: 0

The rules provider's check: 11 drifted before, 11 current after rendering from the declaration;
`CLAUDE.md` names the owner and carries both notes and the two-surface test command. Every workflow
parses; no workflow calls `scripts/process_gate.py` or `scripts/generate-ide-config.py` any more.
The gates workflow is AgentSmith v2.1.0's template byte for byte with its setup reference filled. The
main working tree's 59 uncommitted paths — the frozen template work — are untouched: this change was
made in a separate worktree from `main`.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked — notes once, in the declaration; the workflow is the framework's template
Group 2 · Quality / safety            [x] checked — the rules check moves from warn-only to blocking, and passes
Group 3 · Architecture / hygiene      [x] checked — CI runs no vendored framework script for the gate or the rules
Group 4 · Process                     [x] checked — design before the change; sync in its own vouched commit
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked — drift, no answer and none declared are distinct in the rules check
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      none — the rules check and the gate's ci event are the checks
Mutation-checked:          n/a — configuration and generated documents
Fixtures re-pinned:        the 11 rule files, rendered by the provider
Gates run locally:         agentsmith rules check (11 current); workflow YAML parse; the gate's ci
                          event over this branch before pushing
Declared gaps:             vendored scripts/, runtime/ and fixtures remain until AgentSmith's C9;
                          the security and eval workflows still call them (C6, C7)
```
