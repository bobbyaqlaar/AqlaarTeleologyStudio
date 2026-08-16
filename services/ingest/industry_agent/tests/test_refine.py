from __future__ import annotations

from services.ingest.industry_agent.refine import (
    refine_streams_sync,
    validate_proposal,
)


def test_validate_rejects_bad_framework() -> None:
    proposal = {
        "o2c": {
            "label": "Order to Cash",
            "subtrees": [
                {
                    "framework": "etom",
                    "prefix": "1",
                    "function_unit": "sales",
                    "max_level": 3,
                }
            ],
        }
    }
    errors = validate_proposal(proposal, {"1", "2"})
    assert any("framework" in error.lower() for error in errors)


def test_validate_rejects_unknown_prefix() -> None:
    proposal = {
        "o2c": {
            "label": "Order to Cash",
            "subtrees": [
                {
                    "framework": "apqc",
                    "prefix": "99.9",
                    "function_unit": "sales",
                    "max_level": 3,
                }
            ],
        }
    }
    errors = validate_proposal(proposal, {"1", "2"})
    assert errors


def test_refine_streams_sync_falls_back_on_llm_error(monkeypatch) -> None:
    from services.ingest.industry_agent import refine as refine_mod
    from services.api.llm import LlmUnavailable

    async def boom(*_args, **_kwargs):
        raise LlmUnavailable("nope")

    monkeypatch.setattr(refine_mod, "generate_json", boom)
    draft = {
        "o2c": {"label": "Order to Cash", "subtrees": []},
        "p2p": {"label": "Procure to Pay", "subtrees": []},
        "c2m": {"label": "Concept to Market", "subtrees": []},
        "h2r": {"label": "Hire to Retire", "subtrees": []},
        "t2r": {"label": "Trouble to Resolve", "subtrees": []},
    }
    out = refine_streams_sync(draft, [("1", "Sales")])
    assert out == draft


def test_cli_llm_refine_requires_creds(monkeypatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from typer.testing import CliRunner

    from services.ingest.industry_agent.cli import app

    result = CliRunner().invoke(app, ["sync", "--industry", "retail", "--llm-refine"])
    assert result.exit_code == 1
    combined = (result.stdout or "") + (result.stderr or "")
    assert "OPENROUTER" in combined or "ANTHROPIC" in combined
