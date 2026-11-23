---
status: active
scope:
  - apps/web/components/initiatives/**
  - apps/web/components/review/review-queue-table.tsx
  - apps/web/app/engagements/[id]/initiatives/**
  - apps/web/lib/**
  - services/api/agents_router.py
  - services/api/initiative_draft.py
  - services/api/tests/test_step6_initiatives.py
---
# Consultant Discovery Wizard — Step 6 (Initiatives)

Picks up the Step 0 deferral in `wizard-step1-scope-directory.md` §7: **Deterministic-first Transformation Initiatives** (`initiatives`).

## Problem

1. **AI-only draft**: `POST /agents/{id}/draft-initiatives` calls the LLM first and returns `502` on `LlmUnavailable`. Gap analysis already runs heuristics first and degrades; initiatives do not. A consultant with two loaded processes and low alignment scores gets nothing when the model is down.
2. **Canonical-only labels**: `initiative-card.tsx` / `initiative-linkage.tsx` read `VALUE_STREAM_META` and `FUNCTION_UNIT_MAP` and drop unknown ids, so `custom-*` processes and client-renamed Enterprise Functions disappear. LLM stream ids are lowercased but not checked with `validate_stream_or_custom`, and streams absent from the alignment report can be stored.
3. **Competing CTA**: header link `"Back to alignment"` duplicates WizardFooter Back.
4. **Ad-hoc status**: raw `<p>{statusMessage}</p>`; no `notifyWizardProgressChanged` after draft or accept/dismiss.
5. **Hardcoded score hues**: horizon `"Now"` and accepted border use `emerald-500`.
6. **Chrome**: title `"Transformation initiatives"` and a short breadcrumb, not the wizard chain Scope → Gap Analysis → Initiatives.

## Approach

### 1. Deterministic draft, then AI (`services/api/initiative_draft.py`, `agents_router.draft_initiatives`)
- Pure `deterministic_initiatives(report)` groups alignment units that score **below 70** and appear on **at least two** loaded streams (same function unit, or the stream-wide unit). Worst group first. Cap 5.
- Each candidate: plain-English name/narrative, `streams` (including `custom-*`), `functionUnits`, `streamLinks` (score + step names), `consolidates` (stated gaps), `orgImpact` from org ambitions, horizon `now` if worst &lt; 40 else `next`.
- `normalize_initiative_item` keeps only streams that pass `validate_stream_or_custom` **and** are in the report. Drop an item with fewer than two streams. Custom function-unit ids stay.
- `draft_initiatives`: build report; `409` when fewer than two loaded streams (unchanged). Persist heuristic rows with `source="heuristic"`. Then call the LLM. On success, append normalized LLM rows (`source` = `openrouter` or `claude`) that do not repeat a heuristic name; response `source` is `heuristic+{llm}`. On `LlmUnavailable`, keep heuristic rows and respond `200` with `source="heuristic"` — do not `502` when the rules already ran. Replace prior `draft` rows only when the new set is non-empty. Accepted/dismissed rows stay.

### 2. Route and shell (`initiatives/page.tsx`)
- Keep `currentStep="initiatives"`. Title `Initiatives`. Breadcrumbs Scope & Directory → Gap Analysis → Initiatives.
- Pass `streamDisplays`, `enterpriseFunctions`, `functionUnits`, and loaded stream ids (enabled and baseline-loaded, or `origin === "custom"`).

### 3. Workspace
- `StreamChipBar` over loaded streams (custom labels via `streamDisplays`). A chip shows initiatives whose `streams` include that process.
- Remove the header Back link. WizardFooter is the only Back/Continue.
- `StatusBanner` for draft/accept results. Persistent warning when fewer than two loaded processes; draft button disabled. `notifyWizardProgressChanged` after a successful draft or status write.
- Empty list, chip-with-no-matches, and load failure stay three different states.
- Failed draft or status write leaves the previous list in place.

### 4. Cards and linkage
- Horizon and accepted border use `--status-*` / primary tokens. No Tailwind hue literals.
- Stream labels via `streamShortLabel` / `streamDisplays`. Function chips via `resolveFunctionDisplay` (custom and renamed ids render; they are not dropped).
- Linkage orders streams by the loaded-stream order, not `VALUE_STREAM_ORDER` (custom ids sort last today).
- Per-card source line: `heuristic` → "From alignment scores"; other sources → "AI draft".
- Review queue stream column uses `streamShortLabel` so a custom id on an accepted initiative does not throw.

### 5. Types and tests
- `Initiative.streams`, `functionUnits`, and `streamLinks.streamType` widen to `string`.
- `shell-type.test.ts` pins the three initiative components.
- `test_step6_initiatives.py`: unit cases for the group/threshold/custom/normalize rules; API draft with LLM unavailable still returns heuristic rows that include a custom stream; one loaded stream stays `409`; accepted rows survive a re-draft.

### 6. Blueprint
1. Design (this file).
2. `initiative_draft.py` + `draft_initiatives` + API tests.
3. Page, workspace, card, linkage, types, review column, shell-type pin.
4. Gates: `cd apps/web && npm test` and `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests`.

## Pillars

- P1 applies — This design before source edits.
- P2 applies — Reuses alignment report, StreamChipBar, StatusBanner, WizardFooter, `validate_stream_or_custom`, `resolveFunctionDisplay`. 0 new packages. New module is the pure draft function, not a second agent.
- P3 gap — PB-103.
- P4 applies — `test_step6_initiatives.py` plus shell-type CSS pin and a source contract test for StatusBanner / footer-only navigation.
- P7 applies — Pydantic V2 models unchanged; strict TS; `use client` stays on interactive components.
- P8 gap — PB-103.
- P9 n/a — No orchestration change.
- P10 applies — Existing initiatives LLM stays; it runs after deterministic rows and is optional when unavailable.
- P11 applies — Names, gaps, and custom ids are data. Stream ids are validated before insert.
- P12 applies — No secrets.
- P13 applies — The two-stream `409` stays. Accepted rows are not deleted. No threshold or test is weakened.
- P14 applies — shell-type list gains the initiative components in the same change.
- P15 applies — `source=heuristic` vs `heuristic+llm` vs per-row `openrouter`/`claude`; empty list vs chip miss vs load failure; fewer than two streams is a warning, not an error banner.
- P16 applies — LLM failure still returns heuristic drafts when any exist, and returns an empty `heuristic` result instead of `502` when none exist. A failed status write keeps the prior card. Draft replacement does not run when the new set is empty.

## Deviations

none

## Dependencies

none

## Levers

- `intuitive-journey` — Title Initiatives; WizardFooter only Back/Continue; plain-English candidates.
- `single-source-of-truth` — `streamDisplays` + `enterpriseFunctions` for labels; alignment report is the heuristic input.
- `validate-on-the-receiving-side` — `validate_stream_or_custom` plus membership in the loaded report before a stream is stored.
- `failure-is-not-a-result` — Custom and low-score evidence is shown. LLM down is not an empty lie when heuristics produced rows.
- `no-redundant-artifacts` — Drop the Back-to-alignment header link.
- `matches-the-existing-component-language` — StatusBanner and status CSS tokens.
- `ambiguous-signals` — Heuristic source, AI source, empty, chip miss, and load failure are named apart. Fewer than two streams is a warning, not a drafted zero.
- `when-the-fallback-fails` — LLM failure after a successful heuristic pass still persists those rows; an empty heuristic pass does not wipe existing drafts.
- `test-the-contract` — API asserts stored streams and `source`, not only the helper return.

## Sign-off

- Reviewer: builder self-check (Step 6 slice)
- Date: 2026-11-22
- Gates: `npm test` (112 pass); `pytest services/api/tests/test_step6_initiatives.py` (7 pass). Full `pytest services/api/tests` is 176 pass / 13 fail: steps 2–6 integration return 401 after the session auth fixture leaves `OTS_AUTH_MODE=required` (same failure on unchanged step 2–5 tests); template span tests expect service name `aqlaar-teleology-studio` and see `OntologyStudio`. Both are pre-existing infrastructure, not this slice.
- Browser: run 2026-11-23 on `eng-66d8348d` and `eng-494121e3`. Crash (`visible` before initialization) fixed. Two leftovers recorded in the review Pass 3: raw `custom-claims-intake` in the heuristic sentence; Accept under the sticky footer.
- Levers pass count at sign-off: 2 open findings (Pass 3)
- Status: browser pass done; not a clean review voucher until Pass 3 is closed
