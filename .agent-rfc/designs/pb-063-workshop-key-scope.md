---
status: active
scope:
  - apps/web/lib/workshop/key-intent.ts
  - apps/web/lib/workshop/key-intent.test.ts
  - apps/web/components/workshop/workshop-workspace.tsx
---
# The workshop keys do not reach the control that has focus

## Problem

`WorkshopWorkspace` listens for `keydown` on `window` and returns early only when `event.target.tagName` is `TEXTAREA` or `INPUT`. Every other target falls through to slide navigation: `ArrowRight` and `" "` advance, `ArrowLeft` goes back, and both call `preventDefault`.

The workshop renders controls that own those keys. `Button` is a Base UI button, so it is a real `<button>`: pressing Space on a focused button advances the slide and the `preventDefault` swallows the button's own activation, so the control the presenter is on does nothing at all. `SelectTrigger` is a `<button role="combobox">` and `SelectItem` is `role="option"` inside a popup Base UI portals out of the workshop root, so arrows move the slide instead of the option. A contenteditable region is treated the same way. This is R-17 in `docs/PRODUCT_BACKLOG.md`.

## Approach

- The decision moves out of the effect into a pure `workshopKeyIntent(key, target)` in `apps/web/lib/workshop/key-intent.ts`, returning `"next"`, `"previous"`, or `null`. The component applies the returned intent and nothing else.
- The listener stays on `window`. The presenter's Space has to work when focus is on `body`, which a listener scoped to the workshop container would never receive. Deciding by target rather than by subtree also covers the Base UI popups that portal outside that container.
- A target is not navigable when it, or an ancestor, is a native control (`INPUT`, `TEXTAREA`, `SELECT`, `BUTTON`, `OPTION`), is contenteditable, or carries an ARIA widget role that consumes Space or an arrow: `button`, `checkbox`, `combobox`, `listbox`, `menu`, `menubar`, `menuitem`, `menuitemcheckbox`, `menuitemradio`, `option`, `radio`, `radiogroup`, `searchbox`, `slider`, `spinbutton`, `switch`, `tab`, `tablist`, `textbox`, `treeitem`. Ancestors count because `keydown` targets an inner node for a contenteditable region, for a portaled option row, and for a button whose label is a nested element.
- A link is deliberately not in that set. Space does not activate an `<a>`, so treating the focused "Exit workshop" link as a control would only stop the presenter advancing after tabbing to it.
- `preventDefault` is called only when an intent comes back, so a key the workshop does not use keeps its native behaviour.
- The `started` check and the slide clamping do not change.

## Pillars

- P1 applies — This design before the edits.
- P2 applies — No new package. The predicate is one file under `lib/workshop`, beside `session-plan.ts`.
- P3 gap — PB-103. No new span.
- P4 applies — `key-intent.test.ts` covers Space and both arrows on `body`, on a button, on a `role="combobox"` trigger, on a portaled `role="option"` row, on a textarea, on an input, on a contenteditable region, on a span nested inside a button, and an unused key. `npm test` only runs `lib/**`, so the decision has to live in `lib` for the suite to reach it.
- P7 applies — No `any`. The function takes a narrow structural node type, so it runs under `node:test` with no DOM.
- P8 n/a — No telemetry contract change.
- P9 n/a — No worker.
- P10 n/a — No LLM route.
- P11 n/a — No retrieved document.
- P12 applies — No secret.
- P13 applies — No gate or test weakened. The existing suite still runs.
- P15 applies — "no intent" and "go back" are separate returns. `null` is not conflated with `"previous"` or with slide 0.
- P14 n/a — No fixture re-pin.
- P16 applies — When the target owns the key the handler does nothing, so the control's own behaviour is the recovery path.

## Deviations

none

## Dependencies

none

## Levers

- `keyboard-and-screen-reader-operable` — Every control reachable and usable without a mouse. A focused button, select trigger, option row, or contenteditable region keeps Space and the arrows; the slide only moves when the key was not aimed at a control.
