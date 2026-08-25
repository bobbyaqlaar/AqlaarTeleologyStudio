# Productization B then A — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rubric overrides PB-038 plan for SSO signal integrity (B), then list/workspace empty vs error vs sign-in (A).

**Architecture:** Fail-closed `sso-required` when Keycloak is down; unauth E2E asserts SSO chrome only; middleware `clearTokenCookies` on failed refresh. List and client workspaces classify load as auth / error / empty / ready.

**Tech Stack:** Playwright `sso-required`, Next middleware, React client workspaces, Node `tsx --test`.

## Global Constraints

1. TDD.
2. This slice **overrides** PB-038 plan items: skip-as-green, Acme unauth assert, middleware fail-without-clear.
3. Reuse `AuthRequiredState` / `isAuthRequiredError`. No auth-mode chrome.
4. Archive PB-046.

---

### Task 1 — B: middleware clear + tests

Failed exchange: `clearTokenCookies` then `next()` (still no loop). Assert both cookies `maxAge === 0`.

- [x] Done

### Task 2 — B: fail-closed SSO E2E + drop Acme

`sso-required.spec.ts` `beforeAll`: if Keycloak down, **throw**. Remove per-test `test.skip`. Unauth test: SSO chrome only; no `Acme Corp` / `Digital transformation`.

- [x] Done

### Task 3 — A: list + workspaces

List: `loadError` vs empty vs auth. Copy: **Couldn't load engagements**. Workspaces: catch 401 → `AuthRequiredState`; other errors → **Couldn't load** + try again. Shared helper so catch logic is not cloned eight times.

- [x] Done

### Task 4 — Docs, archive, three review passes

- [x] Docs + archive (reviews follow)
