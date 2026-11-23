# Template model conformance (Pydantic V2 + OTel spans) — Implementation Plan

> Written **before** the build (2026-09-15), in answer to the conformance audit of S1/S2 against AgentSmith's rules. Steps use checkbox syntax for tracking.

**Goal:** bring the template component model (S1 + S2) into line with two AgentSmith rules it broke:

- `.cursorrules` §7 / §17 — **Pydantic V2 for all data models**;
- §3 — **OpenTelemetry spans for all execution**, with the identity attributes the rule lists.

Behaviour stays the same: every existing test keeps passing unchanged, apart from mechanical constructor keyword changes.

**Architecture:**

- **Models.** Every dataclass in `services/templates/**` and `services/api/template_store.py` becomes a Pydantic V2 `BaseModel`. Previously frozen types get `model_config = ConfigDict(frozen=True)`; `dataclasses.replace` becomes `model_copy(update=…)`.
- **Tracing.** Reuse the vendored AgentSmith runtime; don't build a second tracer:
  - `runtime.tracing.configure_tracing` + `runtime.otlp.span_exporter` install the provider;
  - `runtime.tracing.agent_span` opens spans;
  - `runtime.tenancy.agent_context` binds `tenant.id` / `agent.role`.
  - One module, `services/templates/tracing.py`, is the only place template code touches OTel.

**Tech stack:** Pydantic 2 (already present), `opentelemetry-sdk` + `opentelemetry-exporter-otlp-proto-http` (new, pinned `>=1.20,<2.0` as `runtime/otlp.py` recommends), pytest with the SDK's `InMemorySpanExporter`.

**Spec / design:**

- `.agent-rfc/designs/template-conformance.md` (process-gate design).
- Parent: `docs/superpowers/specs/2026-09-15-template-component-model-design.md`.

## Global constraints

1. No behaviour change. `validate_pack`, the projection golden, the baseline contract (60/60) and the store semantics stay identical.
2. Tracing never changes a result or raises into a business path (the runtime is fail-open); a missing endpoint is *said*, not silent.
3. Spans carry ids and counts only, never pack content, so every redaction profile (dev / staging / prod) is satisfied without payload capture.
4. Do not convert dataclasses outside the template model (`audit.Actor`, `ShaclViolation`, `IndustryResult`, `thesaurus_dedup`). Log them as pre-existing siblings with a trigger.
5. No formatting churn outside touched lines.

---

## Files

- Modify:
  - `services/templates/{model,catalog,validate,scope,projector}.py`
  - `services/templates/importers/{apqc,baseline_check}.py`
  - `services/api/template_store.py`
  - `services/templates/cli.py`
- Create:
  - `services/templates/tracing.py`
  - `services/api/tests/test_template_tracing.py`
  - `services/api/tests/test_template_models.py`
- Modify tests only where a positional constructor call must become keyword.
- Modify: `pyproject.toml`, `uv.lock` (OTel deps), `.agenticframework/tenant.yaml` (declare `tenant.owner`, which `resource_attributes` already reads).
- Docs: SPECS §3.4 (tracing line), OPERATIONS §3.3 (endpoint env), backlog.

---

### Task 1: Failing tests first

- [ ] `test_template_models.py`: every data model class in the template package is a `pydantic.BaseModel` subclass. Collect them by importing the modules and inspecting classes defined there, not a hand list, so a new dataclass fails. Frozen ones reject assignment.
- [ ] `test_template_tracing.py` (in-memory exporter installed through `runtime.tracing.configure_tracing`):
  - `project()` → span `agent.template.project` with `agent.pack_id`, `agent.triples`.
  - `save_pack()` → `agent.template.save_pack` with `agent.written`, `agent.version`.
  - `import_source()` → `agent.template.import_apqc`.
  - `compare_pack()` → `agent.template.verify_baselines`.
  - Every span carries:
    - resource: `project.name`, `environment`, `agent.owner_id`;
    - span attributes: `tenant.id`, `agent.role`, `agent.name`.
  - A failing `project()` still produces a span with `agent.error = ProjectionError`.
  - The CLI with no endpoint says "spans not exported"; with the provider installed it force-flushes before exit.
- [ ] Run both and confirm they fail for the right reason.

### Task 2: Pydantic V2 models

- [ ] Convert `model.py` (Pack, Component, Attribute, Edge, Axiom), `catalog.Param/Signature`, `validate.PackIssue`, `scope.ScopedElement`, `projector._Rows`, `apqc.ReferenceSource/ImportResult`, `baseline_check.StreamComparison`, `template_store.SaveResult`.
- [ ] Rewrite positional constructor calls to keyword calls, touching only the call-site argument tokens.
- [ ] `replace()` → `model_copy(update=…)` in `template_store.py`.
- [ ] Full gates green; Task 1 model test passes.

### Task 3: Tracing

- [ ] `services/templates/tracing.py`:
  - `template_span(step, role, **attrs)` = `agent_context(role, tenant_id=resolve_tenant_id())` + `agent_span(f"template.{step}", agent.name="ots-templates", …)`.
  - `configure_cli_tracing()` → provider plus an "exporting to <url>" / "not exported" notice.
  - `flush()`.
- [ ] Wrap `project`, `save_pack`, `delete_component`, `import_source`, `compare_pack`. In the CLI, configure once in the Typer callback and flush on exit.
- [ ] Declare `tenant.owner` in `tenant.yaml`.
- [ ] Task 1 tracing tests pass; full gates green.

### Task 4: Docs, review, sign-off

- [ ] SPECS / OPERATIONS / backlog updated. The declared gap `llm.model_name` is not stamped on non-LLM spans (a placeholder would be a false value).
- [ ] Review passes against every lever until one finds 0; the validation checklist sign-off block goes in the review record.
