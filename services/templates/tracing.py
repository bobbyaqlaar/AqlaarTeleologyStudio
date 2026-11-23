"""OpenTelemetry for the template model — the only template module that touches
tracing (AgentSmith pillar 3).

Plain OpenTelemetry against AgentSmith's telemetry contract (contract/telemetry/v1
there; .agent-rfc/designs/telemetry-contract-tenant.md here): no AgentSmith code
is imported. The attribute names are the contract's catalogue:

- Resource: service.name, project.name, environment, agent.owner_id, and
  governance.telemetry.contract — which contract these spans claim to speak
- every span: tenant.id, agent.role, run.id (one per process — a CLI invocation
  is a run), agent.name, agent.step, agent.kind, agent.duration_ms, agent.error

Spans carry ids and counts only — never pack content — so no payload attribute
exists for any redaction profile to scrub, and nothing here may add one.
llm.model_name is deliberately absent: no LLM is called on these paths, and a
placeholder would be a false value (declared gap, see
.agent-rfc/designs/template-conformance.md).
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

AGENT_NAME = "ots-templates"
TELEMETRY_CONTRACT = 1
NOT_EXPORTED = "tracing: no OTLP endpoint configured — spans are NOT exported (set OTEL_EXPORTER_OTLP_ENDPOINT, e.g. http://localhost:6006/v1/traces)"

_REPO = Path(__file__).resolve().parents[2]
_TRACES_PATH = "/v1/traces"
_ENVIRONMENTS = {
    "development": "development",
    "dev": "development",
    "testing": "development",
    "test": "development",
    "staging": "staging",
    "stage": "staging",
    "production": "production",
    "prod": "production",
}
# One run per process: every span this process emits belongs to it.
_RUN_ID = uuid.uuid4().hex


def _declared() -> dict[str, Any]:
    """`tenant:` from .agenticframework/tenant.yaml, or {} — never raises."""
    try:
        import yaml

        data = yaml.safe_load(
            (_REPO / ".agenticframework" / "tenant.yaml").read_text(encoding="utf-8")
        )
        tenant = (data or {}).get("tenant") or {}
        return tenant if isinstance(tenant, dict) else {}
    except Exception:  # a missing or unreadable declaration leaves the attribute absent
        return {}


class TenantDeclarationError(RuntimeError):
    """`.agenticframework/tenant.yaml` is missing a required identity field."""


def _require_declared(key: str) -> str:
    value = str(_declared().get(key) or "").strip()
    if not value:
        raise TenantDeclarationError(
            f"tenant.{key} is not set in .agenticframework/tenant.yaml."
        )
    return value


def _tenant_id() -> str | None:
    """`tenant.id` from `.agenticframework/tenant.yaml`.

    Same declaration as `runtime.tenancy.tenant_id_from_config` and
    `scripts/_shared._tenant_id`. This module does not import runtime.
    `TENANT_ID` / `AGENT_TENANT_ID` are not read: a shell value would
    disagree with the file the other readers use.
    """
    declared = str(_declared().get("id") or "").strip()
    if declared:
        return declared
    logger.warning("tracing: tenant id unresolved; spans lack tenant.id")
    return None


def resource_attributes() -> dict[str, Any]:
    """The per-process half: what every span of this process inherits."""
    project = _require_declared("name")
    attrs: dict[str, Any] = {
        "service.name": project,
        "project.name": project,
        # Unset or unknown is production: the strictest reading, never silently development.
        "environment": _ENVIRONMENTS.get(
            os.environ.get("ENVIRONMENT", "").strip().lower(), "production"
        ),
        "governance.telemetry.contract": TELEMETRY_CONTRACT,
    }
    attrs["agent.owner_id"] = _require_declared("owner")
    return attrs


def traces_endpoint() -> str | None:
    """Where spans go: the OTLP variables, then this repository's deploy variable.

    `OTEL_EXPORTER_OTLP_ENDPOINT` is a base by the OTLP spec, but this repository
    (docs/OPERATIONS.md) sets it to a full `…/v1/traces` URL — so the path is
    appended only when it is not already there."""
    explicit = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "").strip()
    if explicit:
        return explicit
    for var in ("OTEL_EXPORTER_OTLP_ENDPOINT", "AGENT_PHOENIX_ENDPOINT"):
        base = os.environ.get(var, "").strip().rstrip("/")
        if base:
            return base if base.endswith(_TRACES_PATH) else base + _TRACES_PATH
    return None


_warned_unavailable = False
# What THIS module installed: None = nothing yet; "" = provider without exporter;
# otherwise the export URL. Lets the notice describe the provider that is
# actually active instead of re-reading the environment.
_installed_export: str | None = None


def _runtime_or_none():  # noqa: ANN202 — an OpenTelemetry tracer, or None
    """The tracer, or None — tracing must never break a step."""
    global _warned_unavailable
    try:
        from opentelemetry import trace

        return trace.get_tracer("ots.templates")
    except Exception as exc:
        if not _warned_unavailable:
            logger.warning(
                "tracing: OpenTelemetry unavailable (%s); template spans are no-ops",
                exc,
            )
            _warned_unavailable = True
        return None


class _NoSpan:
    def set_attribute(self, key: str, value: Any) -> None:
        return None


@contextmanager
def template_span(step: str, *, role: str, **attributes: Any) -> Iterator[Any]:
    """A span `agent.template.<step>` bound to this tenant, role and run.

    Yields the span so callers can add result counts. Exceptions propagate
    unchanged, with `agent.error` stamped on the way out. If OpenTelemetry
    cannot be imported the step still runs, under a no-op span (warned once).
    """
    tracer = _runtime_or_none()
    if tracer is None:
        yield _NoSpan()
        return
    start = time.perf_counter()
    with tracer.start_as_current_span(f"agent.template.{step}") as span:
        _set(span, "agent.role", role)
        _set(span, "tenant.id", _tenant_id())
        _set(span, "run.id", _RUN_ID)
        set_attributes(
            span, step=f"template.{step}", kind="step", name=AGENT_NAME, **attributes
        )
        try:
            yield span
        except Exception as exc:
            _set(span, "agent.error", type(exc).__name__)
            try:
                span.record_exception(exc)
            except (
                Exception
            ):  # fail-open: record_exception must not mask the step error
                pass
            raise
        finally:
            _set(span, "agent.duration_ms", (time.perf_counter() - start) * 1000)


def _set(span: Any, key: str, value: Any) -> None:
    if value is None:
        return
    try:
        span.set_attribute(key, value)
    except Exception:  # fail-open: a span attribute must not fail the step
        pass


def set_attributes(span: Any, **attributes: Any) -> None:
    """Record result attributes under `agent.*`, fail-open."""
    for key, value in attributes.items():
        _set(span, f"agent.{key}", value)


def configure_cli_tracing() -> str:
    """Install a provider once per process; return a notice that describes the
    provider actually active — exporting, not exported, or installed by someone
    else."""
    global _installed_export
    attrs = resource_attributes()
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider

        if _installed_export is None:
            if isinstance(trace.get_tracer_provider(), TracerProvider):
                return "tracing: an OpenTelemetry provider was already installed by other code — export is whatever it configured"
            provider = TracerProvider(resource=Resource.create(attrs))
            endpoint = traces_endpoint()
            if endpoint:
                from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                    OTLPSpanExporter,
                )
                from opentelemetry.sdk.trace.export import BatchSpanProcessor

                provider.add_span_processor(
                    BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint))
                )
            trace.set_tracer_provider(provider)
            _installed_export = endpoint or ""
    except TenantDeclarationError:
        raise
    except Exception as exc:  # fail-open, but said
        return f"tracing: setup failed ({type(exc).__name__}: {exc}) — spans are NOT exported"
    return (
        f"tracing: exporting spans to {_installed_export}"
        if _installed_export
        else NOT_EXPORTED
    )


def flush(timeout_millis: int = 5000) -> None:
    """Force-flush before a short-lived process exits (batch export otherwise drops spans)."""
    try:
        from opentelemetry import trace

        provider = trace.get_tracer_provider()
        if hasattr(provider, "force_flush"):
            provider.force_flush(timeout_millis)
    except Exception:  # fail-open: flush must not fail process exit
        pass
