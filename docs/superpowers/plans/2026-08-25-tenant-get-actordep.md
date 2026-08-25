# Remaining tenant GET ActorDep + 401 siblings — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Required-mode anonymous tenant reads 401. Connector preview/apply rethrow 401/403. Generated BPMN uses `apiDownload` (cookie Bearer + one refresh-retry).

**Architecture:** `actor: Actor = ActorDep` on remaining tenant GETs. Public catalogs stay open: `profiles_router`, ontology `baselines` + thesaurus search. Keep lazy GET-write seed from PB-044. Do not change plan-mandated skip/Acme-unauth/middleware-fail-without-clear.

**Tech Stack:** FastAPI ActorDep, pytest, Node `tsx --test`.

## Global Constraints

1. TDD.
2. Same gate on tenant reads as list/get/progress/GET-write.
3. Do not hide 401 as empty import result.
4. Archive PB-045.

---

### Task 1: Tenant GET ActorDep

**Files:** comments, alignment, reality, solutions, ontology graph GET, process-model GETs, audit list+csv.

- [ ] Failing 401 tests for those paths (no Bearer, required mode).
- [ ] Add `ActorDep`.
- [ ] Commit.

### Task 2: Connector 401 + BPMN `apiDownload`

- [ ] Failing tests: preview/apply 401 rethrow; 5xx still result payload; `fetchGeneratedBpmn` uses `apiDownload`.
- [ ] Implement. `isAuthRequiredError` on engagement-list catch.
- [ ] Commit.

### Task 3: Archive PB-045
