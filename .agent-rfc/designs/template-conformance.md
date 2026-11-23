---
status: active
scope:
  - services/templates/**
  - services/api/template_store.py
  - services/api/tests/test_template_*.py
  - services/api/tests/template_fixtures.py
  - pyproject.toml
  - uv.lock
  - .agenticframework/tenant.yaml
---
# Template model conformance — Pydantic V2 models and OTel spans

Plan: `docs/superpowers/plans/2026-09-15-template-conformance.md` (written before this build).
Parent: `docs/superpowers/specs/2026-09-15-template-component-model-design.md`.

## Problem

The conformance audit (2026-09-15) of template model S1/S2 found two rules broken in shipped code:

- **`.cursorrules` §7 / §17 — "Python/FastAPI: Pydantic V2 for all models".** The template package defines its data models as `@dataclass`: Pack, Component, Attribute, Edge, Axiom, PackIssue, Param, Signature, ScopedElement, ReferenceSource, ImportResult, StreamComparison, SaveResult and the projector's row holder.
- **§3 — "All execution must emit OpenTelemetry spans".** Spans go to `http://localhost:6006/v1/traces` and carry agent.name, agent.role, agent.owner_id, tenant.id, llm.model_name, project.name and environment. Nothing in the template model (CLI, importer, projector, store writes) emits a span. OTS product code has no OTel at all.

## Approach

**Models.**

- Each listed dataclass becomes `pydantic.BaseModel` (V2); the previously frozen ones get `ConfigDict(frozen=True)`.
- Constructor calls become keyword calls, editing only the call-site argument tokens so formatting survives.
- `dataclasses.replace` becomes `model_copy(update=…)`.
- No field, default or behaviour changes. All existing tests stay green, and the projection golden plus the 60/60 baseline contract are the behaviour pins.
- A new test scans every template-model source file with the AST for `dataclasses` imports and `@dataclass` classes, so a future dataclass fails CI without anyone listing it (`guards-must-be-able-to-fail`). A second test asserts the named models are `BaseModel`s and the frozen ones reject mutation.

**Tracing — reuse the vendored runtime; no second tracer.**

- **`services/templates/tracing.py`** is the only template module that touches tracing.
  - `template_span(step, *, role, **attrs)`:
    - `runtime.tenancy.agent_context(role=role, tenant_id=resolve_tenant_id())`, so the runtime's `AgentIdentityProcessor` stamps `tenant.id` and `agent.role`;
    - `runtime.tracing.agent_span(f"template.{step}", **attrs)`, giving span `agent.template.<step>` with `agent.step`, `agent.duration_ms` and `agent.error` on failure. `agent.name = ots-templates` is set on the opened span, because `agent_span`'s own first parameter is already called `name`;
    - fail-open, so it never changes a result.
  - `configure_cli_tracing()`:
    - `runtime.tracing.configure_tracing(exporter=runtime.otlp.span_exporter())`, whose Resource carries `project.name`, `environment`, `service.name` and `agent.owner_id`, and whose `TraceRedactor` stays on;
    - it returns a one-line notice describing the provider **actually installed** in this process: exporting to a URL, **not exported** (no endpoint when installed), or "already installed by other code". It is never a re-read of the environment (`ambiguous-signals`).
  - If `runtime` cannot be imported, `template_span` yields a no-op span and warns once; the step still runs (`when-the-fallback-fails`).
  - `flush()` force-flushes the provider before a short-lived CLI exits; the batch processor otherwise loses spans.
- **Spans:**
  - `project`: pack_id, dependencies, triples;
  - `save_pack`: pack_id, written, version;
  - `delete_component`: pack_id, component_id;
  - `import_apqc`: slug, pcf_version, components, edges, warnings;
  - `verify_baselines`: pack_id, per-status counts.
  - All ids and counts only, no pack content, so the dev/staging/prod content policy holds under every redaction profile.
- **CLI:** the Typer callback configures tracing once, prints the notice to stderr, wraps each command in a root span, and flushes on exit.
- **Owner:** `tenant.yaml` gains `tenant.owner` (the owner already named in `AGENTS.md`), which `resource_attributes` reads as `agent.owner_id`.
- **Dependencies:** `opentelemetry-sdk` and `opentelemetry-exporter-otlp-proto-http` at `>=1.20,<2.0`, the range `runtime/otlp.py` names. PO-approved ("do all 4"); the transitive additions are listed in the review.

**Declared gaps (split claim, `gate-integrity`):**

- `llm.model_name` is not stamped on these spans: no LLM is called, and the runtime omits unknown values rather than inventing placeholders.
- Span **export** to Phoenix is proven with an in-memory exporter in tests and by the CLI notice. A live Phoenix round trip is verified manually, not in CI.

**Not in scope (logged, with trigger):** dataclasses outside the template model (`audit.Actor`, `ingest.shacl_validate.ShaclViolation`, `industry_agent.agent.IndustryResult`, `ingest.thesaurus_dedup`) and OTel for the rest of OTS (API routers, agents, ingest). Backlog items with triggers.

## Pillars

- P1 applies — design and plan precede this build, and the plan was written first this time.
- P2 applies — tracing reuses `runtime/tracing.py`, `runtime/otlp.py` and `runtime/tenancy.py`; no second tracer.
- P3 applies — this slice exists to add it: `template_span` wraps project, save, delete, import and verify, and the CLI installs the provider and flushes.
- P4 applies — failing tests first (17 dataclass uses, a missing tracing module), then the build; the AST scanner proves it can fail.
- P7 applies — every template model is Pydantic V2, with an AST test that forbids a new dataclass.
- P8 applies — the endpoint is resolved through `runtime/otlp.py`, never hardcoded.
- P9, P10 n/a — no orchestration, no LLM call on these paths.
- P11 applies — no new untrusted input.
- P12 applies — spans carry ids and counts only, never pack content, so no credential or personal datum can ride on them.
- P13 applies — the live Phoenix round trip is declared as verified manually rather than claimed for CI.
- P14 applies — the golden projection and baseline contract are unchanged and re-verified.
- P15 applies — the CLI notice reports the provider actually installed, and distinguishes exported / not exported / already installed.
- P16 applies — without the runtime, `template_span` yields a no-op span and the step still runs.

## Deviations

none

## Dependencies

opentelemetry-sdk>=1.20,<2.0 and opentelemetry-exporter-otlp-proto-http>=1.20,<2.0 (direct, owner-approved); transitive additions listed in the review.

## Levers

- `use-existing-apis` — `runtime.tracing` / `runtime.otlp` / `runtime.tenancy` provide provider, identity, redaction and endpoint resolution; no parallel tracer.
- `single-source-of-truth` — `services/templates/tracing.py` is the only template-side tracing entry.
- `guards-must-be-able-to-fail` — the model test discovers classes by inspection; the tracing test asserts attributes on emitted spans, including the error path.
- `test-the-contract` — spans are asserted from the exporter (the artifact), not from the helper's arguments.
- `ambiguous-signals` — "exporting to URL" vs "not exported (no endpoint)" is printed; `llm.model_name` is declared absent, not faked.
- `failure-mode-visibility` — `agent.error` is recorded on failing steps; the CLI flushes so spans aren't lost on exit.
- `when-the-fallback-fails` — tracing setup failure degrades to the runtime's no-op span and is reported in the notice; business code is unaffected.
- `environment-parity` — the same code runs with an endpoint (dev Phoenix, CI secret) or without, differing only in export.
- `implemented-not-invoked` — the CLI callback installs the provider; without it every span would be a no-op (the runtime docstring's KYC lesson).
- `grep-for-siblings` — non-template dataclasses and uninstrumented OTS paths are enumerated and logged, not silently left.
- `docs-match-behaviour` — SPECS / OPERATIONS / backlog are updated in the same change.
- `no-redundant-artifacts` — no formatting churn outside touched lines.
