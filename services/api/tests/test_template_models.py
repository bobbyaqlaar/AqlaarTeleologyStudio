"""AgentSmith rule (.cursorrules §7/§17): Pydantic V2 for all data models.

Scans the template model's source with the AST, so a newly added dataclass in
any of these files fails here without anyone listing it.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

REPO = Path(__file__).resolve().parents[3]
SOURCES = sorted((REPO / "services" / "templates").rglob("*.py")) + [
    REPO / "services" / "api" / "template_store.py"
]


def _dataclass_uses(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "dataclasses":
            found.append(f"{path.name}:{node.lineno} imports dataclasses")
        if isinstance(node, ast.Import) and any(
            a.name == "dataclasses" for a in node.names
        ):
            found.append(f"{path.name}:{node.lineno} imports dataclasses")
        if isinstance(node, ast.ClassDef):
            for deco in node.decorator_list:
                target = deco.func if isinstance(deco, ast.Call) else deco
                name = getattr(target, "id", None) or getattr(target, "attr", None)
                if name == "dataclass":
                    found.append(f"{path.name}:{node.lineno} @dataclass {node.name}")
    return found


def test_scan_covers_the_template_package() -> None:
    names = {p.name for p in SOURCES}
    assert {"model.py", "validate.py", "apqc.py", "template_store.py"} <= names


def test_no_dataclasses_in_the_template_model() -> None:
    offenders = [hit for path in SOURCES for hit in _dataclass_uses(path)]
    assert offenders == []


def test_scanner_can_fail(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        "from dataclasses import dataclass\n@dataclass(frozen=True)\nclass X:\n    a: int\n",
        encoding="utf-8",
    )
    assert len(_dataclass_uses(sample)) == 2


def test_models_are_pydantic_and_frozen_ones_reject_mutation() -> None:
    from services.templates.catalog import Param, Signature
    from services.templates.importers.apqc import ImportResult, ReferenceSource
    from services.templates.importers.baseline_check import StreamComparison
    from services.templates.model import Attribute, Axiom, Component, Edge, Pack
    from services.templates.scope import ScopedElement
    from services.templates.validate import PackIssue

    for cls in (
        Pack,
        Component,
        Attribute,
        Edge,
        Axiom,
        PackIssue,
        Param,
        Signature,
        ScopedElement,
        ReferenceSource,
        ImportResult,
        StreamComparison,
    ):
        assert issubclass(cls, BaseModel), cls
    issue = PackIssue(code="x", element_id=None, message="m")
    with pytest.raises(ValidationError):
        issue.code = "y"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        Component(id="c", pattern="p", key="k", label=None)  # type: ignore[arg-type]
