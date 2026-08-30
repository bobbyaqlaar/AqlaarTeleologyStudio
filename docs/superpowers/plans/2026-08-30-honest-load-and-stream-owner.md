# Always-honest loads and one stream owner — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (this session). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Comment and progress reads throw on failed HTTP responses. Process/Ontology hrefs use the first loaded baseline from `engagement.get()`, never a silent O2C guess.

**Architecture:** `firstLoadedStream(engagement)` is the only stream catalog. `AppShell` passes it to sidebar and stepper. `commentService.list` / `listOpen` and `getProgress` call `apiFetch` only. Stepper shows nested Couldn't load on thrown 5xx.

**Tech Stack:** Next.js App Router, `tsx --test`, existing `workspace-load.ts` helpers.

## Global Constraints

1. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
2. Keep copy: "Couldn't load…", "Sign in required", "No comments yet", "No engagements yet".
3. Do not restyle tokens or named-state look.
4. Do not add new load kinds in `workspace-load.ts`.
5. Spec: `docs/superpowers/specs/2026-08-30-honest-load-and-stream-owner-design.md`

See that spec for files, tests, and approve-when.

- [x] Always-honest `commentService.list` / `listOpen` and `getProgress`
- [x] One stream owner: `firstLoadedStream` from `get()` into `AppShell`
- [x] Unknown stream does not emit `/streams/o2c/...`
- [x] Stepper 5xx → nested Couldn't load; sidebar does not call `getProgress`
- [x] Hygiene: Role radio docs, Playwright required web reuse, unused iteration fields

---
