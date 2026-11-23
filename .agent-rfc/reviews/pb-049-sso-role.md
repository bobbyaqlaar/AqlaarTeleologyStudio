# Review — pb-049-sso-role

Design: `.agent-rfc/designs/pb-049-sso-role.md`

**Files:** `services/api/auth.py`, `services/api/audit.py`, `services/api/tests/test_sso_role.py`, `apps/web/lib/auth/session-from-tokens.ts`, `apps/web/lib/auth/session-from-tokens.test.ts`, `apps/web/lib/types/index.ts`, `apps/web/lib/auth/session.ts`, `infra/keycloak/ots-realm.json`

## Pass 1 — findings: 0

- `guards-must-be-able-to-fail` — OK. `claims_to_identity` raises HTTP 401 when `realm_access.roles` is missing or contains none of `administrator`, `stakeholder`, `consultant`. `get_actor` calls that function outside the `decode_bearer` try, so the 401 is not rewritten into a demo actor. `otsRoleFromRealmRoles` throws the same condition, and `sessionFromTokenResponse` uses it before storing a session.
- `channel-precedence` — OK. A bearer token still wins over `X-OTS-User-*`. The header path still defaults a missing role to `consultant`. That is the demo channel, not the token fallback.
- `ambiguous-signals` — OK. `administrator` is chosen only when that realm role is present. It is not the fallback. `canEditAll` stays `role === "consultant"` and `canApprove` stays `role === "stakeholder"`, so naming the role does not grant PB-080 edit powers. `roleFromSession(null)` still returns `consultant` for the unsigned demo switcher. The switcher still offers only consultant and stakeholder.
- `declared-vs-enforced` — OK for this slice. `decode_bearer` passes `audience=expected_audience()` and `verify_aud: True`. An empty or whitespace `OTS_OIDC_AUDIENCE` still resolves to `ots-web`. The unit test asserts those kwargs. It does not present a forged token to a live JWKS. The realm file adds the `ots-web` access-token audience mapper and an `administrator` role with no demo user. A Keycloak process that already imported the old realm keeps minting `aud=account` until that realm is reimported. Those tokens will then fail `verify_aud`.

This pass does not close PB-047, PB-048, or PB-080. Function-unit scope still comes from `X-OTS-Function-Units`.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no new screen; demo switcher unchanged
Group 6 · Signal integrity            [x] checked — missing role is 401, not consultant
Group 7 · Auth & session integrity    [x] checked — audience stays on; administrator is not the default
```

Gates run: `pytest services/api/tests/test_sso_role.py` (3 passed). `ruff check` and `ruff format --check` on `auth.py`, `audit.py`, and `test_sso_role.py` passed after formatting the test. `npm test` in `apps/web` (113 passed). `python3 -m json.tool` accepted `ots-realm.json`.
