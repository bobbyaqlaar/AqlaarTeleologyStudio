"""AgentSmith pillar 3: template-model execution emits OpenTelemetry spans that
carry the identity attributes. Asserted on the exported spans (the artifact)."""

from __future__ import annotations

import copy

import pytest
from typer.testing import CliRunner

from services.api.tests.template_fixtures import (
    PACK_FILE,
    captured_spans,
    mini_raw,
    spans_named,
)
from services.templates.cli import app
from services.templates.importers.apqc import import_source, source_for
from services.templates.importers.baseline_check import compare_pack
from services.templates.pack_file import pack_from_dict, read_pack
from services.templates.projector import ProjectionError, project

TENANT_ID = "aqlaar-teleology-studio"


@pytest.fixture(autouse=True)
def declared_tenant(monkeypatch: pytest.MonkeyPatch) -> None:
    """A shell TENANT_ID must not replace tenant.yaml on the span."""
    monkeypatch.setenv("TENANT_ID", "OntologyStudio")
    monkeypatch.setenv("AGENT_TENANT_ID", "other-tenant")
    monkeypatch.setenv("AGENT_PROJECT_NAME", "OtherProject")
    monkeypatch.setenv("AGENT_OWNER_ID", "other@example.com")


@pytest.fixture()
def exporter():  # noqa: ANN201
    memory = captured_spans()
    memory.clear()
    return memory


def _identity(span) -> None:  # noqa: ANN001
    attrs, resource = dict(span.attributes), dict(span.resource.attributes)
    assert attrs["tenant.id"] == TENANT_ID
    assert attrs["agent.name"] == "ots-templates"
    assert attrs["agent.role"]
    assert resource["project.name"] == TENANT_ID
    assert resource["service.name"] == TENANT_ID
    assert resource["environment"] in {"development", "staging", "production"}
    assert resource["agent.owner_id"] == "bobbyaqlaar@gmail.com"


def test_missing_name_or_owner_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    from services.templates.tracing import TenantDeclarationError, resource_attributes

    monkeypatch.setattr("services.templates.tracing._declared", lambda: {})
    with pytest.raises(TenantDeclarationError, match="tenant.name"):
        resource_attributes()
    monkeypatch.setattr(
        "services.templates.tracing._declared",
        lambda: {"name": "aqlaar-teleology-studio"},
    )
    with pytest.raises(TenantDeclarationError, match="tenant.owner"):
        resource_attributes()


def test_project_emits_an_identified_span(exporter) -> None:  # noqa: ANN001
    graph = project(read_pack(PACK_FILE))
    (span,) = spans_named(exporter, "agent.template.project")
    _identity(span)
    assert span.attributes["agent.role"] == "template-projector"
    assert span.attributes["agent.pack_id"] == "mini-p2p"
    assert span.attributes["agent.triples"] == len(graph)


def test_a_failing_step_still_leaves_a_span_with_the_error(exporter) -> None:  # noqa: ANN001
    raw = copy.deepcopy(mini_raw())
    raw["edges"][0]["to"] = "nowhere"
    with pytest.raises(ProjectionError):
        project(pack_from_dict(raw))
    (span,) = spans_named(exporter, "agent.template.project")
    assert span.attributes["agent.error"] == "ProjectionError"
    _identity(span)


def test_import_and_verify_emit_spans_with_counts(exporter) -> None:  # noqa: ANN001
    result = import_source(source_for("generic"))
    compare_pack(result.pack, "generic")
    (imported,) = spans_named(exporter, "agent.template.import_apqc")
    assert imported.attributes["agent.slug"] == "generic"
    assert imported.attributes["agent.components"] == len(result.pack.components)
    assert imported.attributes["agent.warnings"] == 0
    (verified,) = spans_named(exporter, "agent.template.verify_baselines")
    assert verified.attributes["agent.equal"] == 5
    assert verified.attributes["agent.diff"] == 0
    for span in (imported, verified):
        _identity(span)


def test_cli_wraps_the_command_and_says_whether_spans_are_exported(
    exporter,
) -> None:  # noqa: ANN001
    from services.templates import tracing

    result = CliRunner().invoke(app, ["validate", str(PACK_FILE)])
    assert result.exit_code == 0, result.output
    # The notice must describe the provider installed in THIS process — valid
    # whether or not the developer's shell has an OTLP endpoint set.
    expected = (
        f"tracing: exporting spans to {tracing._installed_export}"
        if tracing._installed_export
        else tracing.NOT_EXPORTED
    )
    assert expected in result.output
    (root,) = spans_named(exporter, "agent.template.cli.validate")
    _identity(root)


def test_notice_describes_the_installed_provider_not_the_environment(
    monkeypatch,
) -> None:  # noqa: ANN001
    from services.templates import tracing

    captured_spans()  # installs this process's provider (exporter per the env at that moment)
    before = tracing.configure_cli_tracing()
    monkeypatch.setenv(
        "OTEL_EXPORTER_OTLP_ENDPOINT", "http://example.invalid:4318/v1/traces"
    )
    monkeypatch.setenv(
        "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "http://example.invalid:4318/v1/traces"
    )
    assert tracing.configure_cli_tracing() == before  # not a re-read of the environment


def test_steps_still_run_when_the_runtime_is_unavailable(monkeypatch) -> None:  # noqa: ANN001
    from services.templates import tracing

    monkeypatch.setattr(tracing, "_runtime_or_none", lambda: None)
    graph = project(read_pack(PACK_FILE))
    assert len(graph) > 200
