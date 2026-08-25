# ActorDep GET-write + test-signal — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Required-mode anonymous GETs that currently `commit()` tenant rows return 401 and do not write; always-on tests prove 401-not-mock and Bearer retry.

**Architecture:** Add unused-but-required `actor: Actor = ActorDep` on GET handlers that call `_ensure_state` / auto-insert. Keep lazy seed for authenticated/optional GETs. Do not add ActorDep to remaining read-only tenant GETs in this slice. Do not change plan-mandated skip/Acme-unauth/middleware-fail-without-clear.

**Tech Stack:** FastAPI `ActorDep`, pytest Postgres fixture, Node `tsx --test`, Playwright `sso-required`.

## Global Constraints

1. TDD: failing test before production code.
2. Same gate on those GET-writes as engagement list/get/progress.
3. Do not hide 401 as mock or empty import (out of this slice except `withApiFallback` unit test).
4. Plan-mandated: leave unauth Acme count-0 E2E, Keycloak `test.skip`, middleware no-clear-on-fail.
5. Archive PB-044 when done.

---

## File map

| File | Role |
|------|------|
| `services/api/tests/test_get_write_auth.py` | Required-mode 401 + no-row-commit on GET-write routes |
| `services/api/teleology_router.py` | `get_matrix` ActorDep |
| `services/api/process_router.py` | `get_state` ActorDep |
| `services/api/connectors_router.py` | `list_connections` + `list_mappings` ActorDep |
| `services/api/auth.py` | Docstring: ActorDep reads+writes |
| `services/api/tests/test_engagement_config.py` | List + get-by-id required-mode 401 |
| `apps/web/lib/api/with-api-fallback.test.ts` | 401/403 rethrow; 0/5xx fallback |
| `apps/web/lib/api/backend.test.ts` | Retry Bearer is new token, not echo |
| `apps/web/e2e/sso-required.spec.ts` | After SSO: unique created client |
| `docs/OPERATIONS.md` | required = ActorDep routes |
| `docs/PRODUCT_BACKLOG.md` / `PRODUCT_ARCHIVE.md` | PB-044 |

---

### Task 1: Failing GET-write auth tests + ActorDep

**Files:**
- Create: `services/api/tests/test_get_write_auth.py`
- Modify: `services/api/teleology_router.py`, `process_router.py`, `connectors_router.py`, `auth.py`

- [ ] **Step 1:** Required-mode, no Bearer: GET teleology matrix, process state, connectors list, connectors mappings → 401 `Bearer token required`, zero `TeleologyRowDB` / `ProcessStateRow` / `ConnectorConnectionRow` / `ConnectorMappingRow` for that engagement. Seed engagement with `baseline_loaded=True` o2c so teleology would otherwise insert.

- [ ] **Step 2:** Run tests; expect FAIL (200/404, or rows committed).

- [ ] **Step 3:** `actor: Actor = ActorDep` on those four GETs. Docstring in `auth.py` + OPERATIONS: required gates ActorDep endpoints (reads and writes), not “mutations only”.

- [ ] **Step 4:** Tests pass. Commit.

---

### Task 2: Test-signal tighten

**Files:**
- Modify: `test_engagement_config.py`, `backend.test.ts`, `sso-required.spec.ts`
- Create: `apps/web/lib/api/with-api-fallback.test.ts`

- [ ] **Step 1:** Failing tests: list + get-by-id required 401; `withApiFallback` 401/403 does not call fallback, 0/5xx does; `apiFetch` retry `assert.match` new Bearer; after-SSO unique client visible.

- [ ] **Step 2:** Watch fail.

- [ ] **Step 3:** Minimal production/test-only fixes (E2E unique name is test-only).

- [ ] **Step 4:** `cd apps/web && npm test`; pytest engagement + get-write files. Commit.

---

### Task 3: Archive PB-044 + push

- [ ] Archive PB-044. Push `main` including the two prior docs commits.
