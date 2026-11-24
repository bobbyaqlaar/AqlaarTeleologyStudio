"""Governance CI steps must not swallow a failed command.

The fairness eval's opt-in continue-on-error is not one of these steps.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

GOVERNANCE_WORKFLOWS = (
    ".github/workflows/agentsmith-gates.yml",
    ".github/workflows/ci-python-fastapi.yml",
    ".github/workflows/eval-security.yml",
)


def governance_bypasses(text: str) -> list[str]:
    """Line hits for a step that keeps going after a failure."""
    hits: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if stripped.startswith("continue-on-error:"):
            hits.append(f"{lineno}: continue-on-error")
        if "|| true" in line:
            hits.append(f"{lineno}: || true")
    return hits


def test_scanner_flags_a_swallowed_step() -> None:
    sample = "run: python3 scripts/verify_system.py || true\ncontinue-on-error: true\n"
    hits = governance_bypasses(sample)
    assert any("|| true" in hit for hit in hits)
    assert any("continue-on-error" in hit for hit in hits)


def test_governance_workflows_do_not_swallow_failure() -> None:
    for relative in GOVERNANCE_WORKFLOWS:
        text = (REPO_ROOT / relative).read_text(encoding="utf-8")
        assert governance_bypasses(text) == [], relative
