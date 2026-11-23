"""Tenant identity for the reader this repository still has.

AgentSmith 3.0.0 removed the vendored ``runtime/`` and ``scripts/`` trees.
``services.templates.tracing`` reads ``.agenticframework/tenant.yaml`` and
does not consult ``TENANT_ID``, ``AGENT_TENANT_ID``, ``AGENT_PROJECT_NAME``,
or ``AGENT_OWNER_ID``. A missing ``tenant.id`` still returns None (PB-107);
this file does not treat that as success.
"""

from __future__ import annotations

import pytest

from services.templates.tracing import (
    TenantDeclarationError,
    _tenant_id,
    resource_attributes,
)


def test_declared_tenant_id_ignores_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TENANT_ID", "OntologyStudio")
    monkeypatch.setenv("AGENT_TENANT_ID", "other-tenant")
    assert _tenant_id() == "aqlaar-teleology-studio"


def test_project_and_owner_ignore_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_PROJECT_NAME", "OtherProject")
    monkeypatch.setenv("AGENT_OWNER_ID", "other@example.com")
    attrs = resource_attributes()
    assert attrs["project.name"] == "aqlaar-teleology-studio"
    assert attrs["service.name"] == "aqlaar-teleology-studio"
    assert attrs["agent.owner_id"] == "bobbyaqlaar@gmail.com"


def test_missing_name_and_owner_raise(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.templates.tracing._declared", lambda: {})
    with pytest.raises(TenantDeclarationError, match="tenant.name"):
        resource_attributes()
    monkeypatch.setattr(
        "services.templates.tracing._declared",
        lambda: {"name": "aqlaar-teleology-studio"},
    )
    with pytest.raises(TenantDeclarationError, match="tenant.owner"):
        resource_attributes()
