# Review — pb-063-workshop-key-scope

Design: `.agent-rfc/designs/pb-063-workshop-key-scope.md`

**Files:** `apps/web/lib/workshop/key-intent.ts`, `apps/web/lib/workshop/key-intent.test.ts`, `apps/web/components/workshop/workshop-workspace.tsx`.

## Pass 1 — findings: 1

- `keyboard-and-screen-reader-operable` — OK for the decision itself. A `BUTTON`, a `BUTTON role="combobox"`, a portaled `role="option"` row, a `role="listbox"` popup, `INPUT`, `TEXTAREA`, `SELECT`, a contenteditable region, and any node inside those keep Space and the arrows. The slide still moves from `body`, from a link, and from a non-widget role.
- **Finding 1 — the component narrowed the target too far.** `event.target instanceof HTMLElement ? event.target : null` dropped an `SVGElement` to `null`, and `null` means "no control", so Space would have gone back to the slides while focus sat on an icon inside a button — the same swallowed activation the slice exists to remove. Verified against the code: `SVGElement` does not extend `HTMLElement`, and `KeyTargetNode.isContentEditable` is already optional so that an `Element` satisfies it. Fixed by guarding on `Element`, and covered by a test whose target has no `isContentEditable` at all. Low real-world reach — `[&_svg]:pointer-events-none` on the button variants and a non-focusable `svg` mean focus does not normally land there — but the guard costs nothing and the walk should not stop at a non-HTML element.

## Pass 2 — findings: 0

- `keyboard-and-screen-reader-operable` — The `Element` guard holds. 168 web tests pass, 18 of them this file's.
- Group 1 checked by search, not assumption: `addEventListener("keydown"` appears once in `apps/web`, in this component. There is no second global handler carrying the same bug and nothing to share the predicate with yet.
- The only `role` attributes rendered on the workshop surface are three `role="alert"` in `ask-panel.tsx`, which is not a widget role, so no slide container blocks its own keys.
- `preventDefault` now runs only when an intent came back, so a key the workshop does not use keeps its native behaviour. `started`, the slide clamping, and the effect's dependencies are unchanged.
- A link is left navigable on purpose: Space does not activate an `<a>`, so blocking it would only stop the presenter advancing after tabbing to "Exit workshop".

### Observed, not this slice

- `WorkshopSlide` is imported and unused at `workshop-workspace.tsx:39`. Already unused at `f31e451` — confirmed against `git show HEAD` — so it is pre-existing and not mixed into this bugfix.
- `react-hooks/set-state-in-effect` at line 156 (`void loadData()`) and `react-hooks/exhaustive-deps` at line 537 are pre-existing and outside this diff.
- `tsc` in `apps/web` reports 45 errors before and after this change, none in `key-intent.ts` and none in the changed lines. Per `docs/review-levers.md` § Repo gates, full `tsc` is not a gate here.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one predicate in lib/workshop; the app has exactly one global keydown handler
Group 2 · Quality / safety            [x] checked — no `any`; the ancestor walk is bounded by parentElement reaching null
Group 3 · Architecture / hygiene      [x] checked — no new package; decision in lib so the suite reaches it
Group 4 · Process                     [x] checked — PB-063 archived, R-17 closed with a dated sentence
Group 5 · Intuitive UI                [x] checked — the focused control keeps its own keys; Space from the slide still advances
Group 6 · Signal integrity            [x] checked — "no intent" is null, not "previous" and not slide 0
Group 7 · Auth & session integrity    [x] checked — no auth, role, or session surface touched
```

Gates run: `cd apps/web && npm test` (168 passed, 18 in `key-intent.test.ts`). `npx eslint` on the three files reports no finding inside this diff.

The workshop page was **not** clicked: `localhost:3001` and `localhost:8000` did not answer, and this slice did not stand up Postgres, Fuseki, and the API to reach a started session. The keyboard behaviour is covered at the decision level only. GitHub has not run this `main`.
