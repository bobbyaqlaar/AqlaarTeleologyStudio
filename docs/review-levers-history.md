# Review levers — pre-AgentSmith history

This is this repo's own review-levers list as it stood before onboarding
AgentSmith on 2026-09-12 — its own numbered scheme, evolved independently
inside this repo rather than copied from anywhere. It is kept verbatim below
for history and is no longer the active checklist: [`review-levers.md`](./review-levers.md)
now inherits from AgentSmith's canonical `docs/review-levers.md`, per the
reconciliation policy recorded there.

**Six levers from this list had no equivalent in AgentSmith's canonical file
and were merged upstream into the framework in the same change** (each still
carries its own `Caught:`, attributed there as `(from AqlaarTeleologyStudio)`,
and remains active — now under a slug — in the current [`review-levers.md`](./review-levers.md)):

| Lever below | Merged upstream as |
|---|---|
| §6.6 Fixture-truth | `fixture-truth` (Group 6) |
| §7.1 Channel precedence | `channel-precedence` (new Group 7) |
| §7.2 Untrusted request headers are not a session | `untrusted-headers-are-not-a-session` (Group 7) |
| §7.3 Same-request cookie invisibility | `same-request-cookie-invisibility` (Group 7) |
| §7.4 In-flight must not undo logout or navigation | `in-flight-must-not-undo-logout` (Group 7) |
| §7.5 Retry bounds | `retry-bounds` (Group 7) |

No lever below was dropped — the rest (Groups 1-6 minus §6.6) had direct
equivalents already present in AgentSmith's canonical list, in slug form
rather than numbered.

---

# Review levers

Portable checklist for a review pass. Copy this file into a repo; fill **Repo gates** once. Do not fork the lever text per product.

**Add a lever only when a pass using the earlier list missed a real defect.** Keep a one-line *Caught:* (any repo). A lever with no scalp is decoration.

**Plan vs rubric:** if the spec or plan requires what this list calls a defect, stop and ask which governs. Do not silent-fix plan-mandated behavior.

---

## How to run a pass

1. Scope by **what the branch ships** and **what the repo's gates run** (table below), not only the files you edited.
2. Grep siblings when a fix lands at one call site.
3. Run those gates locally on a tree that matches what CI will see (committed files, env, clock).
4. Multi-pass when asked: repeats, gaps, redundancy, then signal integrity.

### Instantiate (once per repo)

| Gate | This checkout |
|------|----------------|
| Unit | `cd apps/web && npm test` |
| API | `uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests` (bare `pytest` / `uv run pytest` collection-fail: no `psycopg`) |
| E2E | Playwright `chromium` and `sso-required` under `apps/web` |
| CI | None in-repo (no `.github/`). Until CI exists, local gates **are** the list. |
| Docs queue | Open: `docs/PRODUCT_BACKLOG.md`. Done: `docs/PRODUCT_ARCHIVE.md` with date + evidence. |
| Product docs | `docs/SPECS.md`, `docs/OPERATIONS.md`, `docs/UserManual.md`, `docs/manual-test-script.md` |

When copying to another repo, replace that table only. Keep lever wording and *Caught:* history.

---

## 1 · DRY & shared code

1. No redundant code, files, or docs at the end of a slice.
2. No copy-paste functions (even under other names or files) — extract to a shared helper.
3. Before a new function: search existing helpers; reuse or extend.
4. Prefer one parameterized helper over near-duplicates (vary by args, not by cloning).
5. Clean dead imports, unused exports, and obsolete docs when the slice finishes.
6. **A catalog belongs to one module.** Valid ids, roles, event types, cookie names, file names — restated elsewhere is a second catalog that will drift.
   *Caught:* result-file catalogs duplicated; `Role` unions in three places; audit events as a union plus two arrays; cookie name string besides the constant.

---

## 2 · Quality / safety

1. Prefer standard, optimized, safe APIs already in the repo — no parallel client or auth stacks.
2. **Same gate on reads and writes** that expose tenant or user data. Mutations and list/get/progress-style reads. No "forgot ActorDep / scope" holes on GET. A GET must not `commit()` / auto-insert tenant rows.
   *Caught:* engagement list/get/progress anonymous while PATCH required auth; teleology/process/connector GET `_ensure_state` writes without `ActorDep`.
3. Do not hide auth failures as offline or mock. Network fallback only for unreachable / 5xx / status 0. Do not return empty/failed **result** payloads on 401/403.
   *Caught:* `catch { return mockSnapshot }` on 401; combined `Promise.all` inside one fallback so a 5xx hid a sibling 401; connector `preview`/`applyPreview` return empty import on any `BackendApiError`.
4. **Environment parity.** Same behavior on a developer machine, CI, and production? Name what differs: runtime, filesystem, clock, git state, secrets.
   *Caught:* `node:crypto` green in `tsc` / unit tests, fail only on `next build`; runtime never loading `.env`; coverage depending on whether the file was committed; `actions/checkout` rewriting mtimes.
5. **A guard must be able to fail.** Assertions inside the `try` they guard; conditions that can never be true; `except Exception` around the check itself.
   *Caught:* `if span is None` on a value that is never None; drivers raising `AssertionError` inside a caught block.

---

## 3 · Architecture / product hygiene

1. Single source of truth for shared catalogs (streams, function units, cookie names) — do not re-home lists across apps.
2. Keep the repo's product docs aligned with shipped behavior; no stale contradictions.
3. Backlog discipline: open items in the open queue; completed items move to the done record with date and evidence (names in **Repo gates**).
4. **Declared vs enforced.** Every control a config or doc declares must be read. Declared-but-unenforced is worse than absent: it looks like a control in an audit and is not one.
   *Caught:* budget cap declared at 5, enforced at 150; tenant/workflow keys declared and unread; Keycloak `use.refresh.tokens` in realm JSON unused until the realm is reimported.
5. **Provenance and precedence.** Where can this value come from, and when two sources disagree, which wins — and is that written down? Distinguish operator-declared from ambient (shell profile, leftover cookies, demo headers).
   *Caught:* shell profile outranking tenant owner; tenant id in six places; two budget keys (dashboard vs enforcement); sessionStorage vs httpOnly cookie vs demo `X-OTS-User-*` vs middleware request header.
6. **Minimal host dependency** *(apply when the slice is operator-machine scripts, not default for app servers).* What does this require beyond the package: a shell profile, a specific shell, a writable `$HOME`, an OS?
   *Caught:* dozens of lines in `~/.zshrc`, none testable, none portable.

---

## 4 · Process

1. Brainstorm → design approve → spec → plan → build (no blind coding).
2. After build, thorough re-review for repeats / gaps / redundancy (multi-pass if asked).
3. Ship small, testable slices; verify before claiming done.
4. **Review the branch, not the diff.** Use **Repo gates**, not "files I touched".
   *Caught:* three clean pass reports while `main` was red for three commits, all failures outside the reviewed diff; pre-existing `tsc` errors outside the slice treated as this branch.
5. **When a fix lands, grep for the siblings.** A fix at one call site and not its neighbours is the most repeated defect class.
   *Caught:* loader fixed on 2 of 3 invocations; graceful-skip on 1 of 2; `withApiFallback` on some services, swallow-all `catch` left on others; workspace `runWorkspaceLoad` while agent-schedule 401 became default-disabled rows and ontology kept a private `try/catch`.
6. **Run the gates locally before pushing**, on a tree CI would see.

---

## 5 · Intuitive UI

1. UI stays on the product journey. No extra chrome that exposes implementation flags (auth mode, env names). Reuse the normal sign-in → work path.
2. **Do not present a failure as a result.** Empty, zero, and unavailable are different on a screen as in a metric.
   *Caught:* failed query as "No failures in the last 24h"; 401 list as "No engagements yet" or mock cards; unsigned required-mode UI showing seed fixtures; 5xx list as seed cards while the screen named "Couldn't load".
3. **Named states must be reachable.** If the product distinguishes sign-in / error / empty / ready, a real input must be able to land on each. A 5xx or network fallback that returns seed or last-success data makes the error state a dead control. Lever 2.3 still allows mock-on-5xx when there is no distinct error UI; it does not excuse swallowing a named "couldn't load".
   *Caught:* list `loadError` never set because `withApiFallback` returned the in-memory snapshot; `runWorkspaceLoad` tests covered 401 and `ok` but not 5xx → `error`.

---

## 6 · Signal integrity — does green mean green?

If this check did not actually run, would anything look different?

1. **Ambiguous signals.** One value must not mean two things. `0.0`, `[]`, `None`, skip — often used for both "measured, all good" and "never measured". Name the states. Last-success payload still in memory is not proof the latest load succeeded.
   *Caught:* rate `0.000` over zero cases; `passed: null` read as fail; `input_tokens=0` for "provider reported none"; teleology/review gated on `!matrix`/`!queue` so a later 401 kept stale data as ready.
2. **Gate integrity.** Can this check fail? Does it verify its own output? Does a threshold still mean something after being moved?
   *Caught:* regenerating an artifact then asserting on that write — green while the committed file was stale; mapper test fed flags it just constructed while the service never threw on 5xx.
3. **Failure-mode visibility.** When this fails, will anyone know? Exit 0 plus a green check is how a gate stops grading.
   *Caught:* suites reporting no verdict and exiting 0; ignored env override; skipped E2E (Keycloak down) treated as pass without reading the skip.
4. **Test the contract, not the helper.** Assert on the artifact or emitted signal, not on the function given the input you just passed it.
   *Caught:* `tenant.id == "acme"` on a call that passed `tenant_id="acme"` while real spans had no tenant; retry `deepEqual` copying `requests[1].authorization` back into the expected value; `engagementListView({ loadError: true })` with no test that `list()` actually throws on 5xx.
5. **A test that cannot fail is a finding.** Sweeps that match nothing; loops over empty collections; guards that exempt themselves.
   *Caught:* import walker resolving zero files, still passing.
6. **Fixture-truth.** Do not prove "not mock / not fake" by forbidding strings that **real seed or shared fixtures** also use. Assert a unique created name, an auth header, or the signed-in chrome.
   *Caught:* post-SSO `expect(Acme Corp).toHaveCount(0)` while the API seed *is* Acme; test passing on skeleton before cards render.

---

## 7 · Auth & session integrity

For any cookie, bearer, or dual client/server session. Skip if the slice has no auth.

1. **Channel precedence.** List every identity channel (storage, httpOnly cookie, demo headers, middleware/internal headers). Which wins, and can a weaker channel impersonate a stronger one? Write it down if two exist.
   *Caught:* RSC Bearer from a browser-settable header; client sessionStorage dying 30s before the access cookie.
2. **Untrusted request headers are not a session.** Anything the browser can set is not equivalent to an httpOnly cookie. Internal headers used for same-request forwarding must be stripped on every continue path and set only after a successful server-side exchange.
   *Caught:* `x-ots-refreshed-access` accepted from the client until strip-on-continue.
3. **Same-request cookie invisibility.** `Set-Cookie` in middleware or a route is not visible to `cookies()` / the app server in that same render. If RSC must see the new access token on that request, copy it onto the forwarded request explicitly.
   *Caught:* idle SSO deep link 401 until the new access token was forwarded as a request header.
4. **In-flight must not undo logout or navigation.** Cookie-clear and token refresh racing `location.assign` or `setAuthSession(null)` must not restore a session the user ended. Use keepalive, await, or a generation/cancelled flag.
   *Caught:* `void fetch(/logout)` aborted by Keycloak redirect; refresh `setAuthSession` after sign-out.
5. **Retry bounds.** At most one refresh-and-retry on 401. No retry storm. Failed refresh clears session; do not treat 401 as mock-offline (see 2.3).
   *Caught:* middleware failed refresh left access and refresh cookies until `clearTokenCookies`.

---

## Maintaining this file

- New defect a full pass missed → add or extend a numbered lever, with *Caught:*.
- Do not delete another repo's *Caught:* when copying; append.
- Repo-specific commands live only in **Repo gates**, not in lever bodies (`self-test.yml`, `~/.zshrc` as *the* CI, product-only file names in the rule text).
- `(+)` in older copies meant "imported from a later pass"; new items are just numbered.
