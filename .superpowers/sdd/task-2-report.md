# Task 2 Report — Knob board + heading font

Worktree: `.worktrees/ui-u1-tokens`

## Summary
- Added editorial GUI knob tokens and semantic role mapping in `apps/web/app/globals.css`.
- Wired `Source_Serif_4` into `apps/web/app/layout.tsx` as `--font-heading-family`.
- Loosened `apps/web/lib/gui-knobs.test.ts` comment matcher from `/\/\* === GUI knobs/` to `/GUI knobs/`.
- Committed task changes on worktree branch.

## TDD Evidence
- RED already established by Task 1 commit `d5048a9 test(ui): lock GUI knob names in globals.css`.
- GREEN targeted command:
  - `cd apps/web && npx tsx --test lib/gui-knobs.test.ts`
  - Result: `# pass 1`, `# fail 0`
- GREEN suite command:
  - `cd apps/web && npm test`
  - Result: `# pass 55`, `# fail 0`

## Verification
- `Source_Serif_4` resolved under project-local TypeScript check before layout edit.
- `npm test` passed fresh after implementation.
- Direct GUI artifact test passed fresh after implementation.

## Commit
- `0f6feb6 feat(ui): add editorial GUI knobs and heading serif`

## Self-review
- Matched brief token values verbatim for light and dark knob blocks.
- Kept `--fn-*` values unchanged.
- Did not modify `workspace-load.ts`, `lib/services/*`, `lib/auth/*`, or `middleware.ts`.
- Concern: current `apps/web/package.json` test script (`tsx --test lib/**/*.test.ts`) reports `55` passing tests and does not appear to include root-level `lib/gui-knobs.test.ts`, so I ran that artifact test directly as separate evidence.

## Database Sync
`cursor_code_db` schema init still cannot enable `pgvector` locally:
- `ERROR:  extension "vector" is not available`
- `ERROR:  access method "hnsw" does not exist`

## Fix applied (2026-08-26)
- Modified `apps/web/package.json` test script to: `tsx --test lib/**/*.test.ts lib/*.test.ts`
- Command run: `cd apps/web && npm test`
- Result: tests 56, pass 56, fail 0. TAP output included GUI knobs test name: `globals.css GUI knobs block names forest gold paper ink and heading family`.

## Review fixes applied (2026-08-26, follow-up)
- Restored strict GUI knob marker assertion in `apps/web/lib/gui-knobs.test.ts`: `/\/\* === GUI knobs/`.
- Added RED check for dark knob wiring, then rewired dark chrome in `apps/web/app/globals.css` so `--gui-forest` now drives `--sidebar` and nearby dark surfaces.
- Command run: `cd apps/web && npx tsx --test lib/gui-knobs.test.ts` then `cd apps/web && npm test`
- Result: tests 56, pass 56, fail 0. TAP output still included GUI knobs test.

Relational sync completed for modified files:

================ SYSTEM DATABASE UPDATE LOGS ================
State Change Registered : MODIFIED
Target Workspace File : apps/web/app/globals.css
Checksum Hash Tracker : fafc4f84d5767d7035fdfd533869de0a70a0437a2e9338e6d36ec3a652da63f9
Structural Nodes Synced : 0 Functions / 0 Classes / 1 Docs Sections
==============================================================

================ SYSTEM DATABASE UPDATE LOGS ================
State Change Registered : MODIFIED
Target Workspace File : apps/web/app/layout.tsx
Checksum Hash Tracker : 75d8ccf75ce63f64df54a18be885f86f841d6f8e09979c77b5df21a43c4abf3a
Structural Nodes Synced : 1 Functions / 0 Classes / 0 Docs Sections
==============================================================
