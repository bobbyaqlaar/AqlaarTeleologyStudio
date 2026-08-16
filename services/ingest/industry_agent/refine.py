"""Optional LLM refinement of agent-draft stream mappings."""

from __future__ import annotations

import asyncio
import logging
import os

from services.api.function_units import FUNCTION_UNITS
from services.api.llm import LlmUnavailable, generate_json
from services.ingest.industry_agent.mapping import (
    STREAM_LABELS,
    STREAM_ORDER,
    STREAM_RULES,
    _to_prefix,
)

logger = logging.getLogger(__name__)

VALID_FUNCTION_UNITS: frozenset[str] = FUNCTION_UNITS


def _build_refine_schema() -> dict:
    stream_block = {
        "type": "object",
        "required": ["label", "subtrees"],
        "properties": {
            "label": {"type": "string"},
            "subtrees": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["framework", "prefix", "function_unit", "max_level"],
                    "properties": {
                        "framework": {"type": "string"},
                        "prefix": {"type": "string"},
                        "function_unit": {"type": "string"},
                        "max_level": {"type": "integer"},
                    },
                },
            },
        },
    }
    return {
        "type": "object",
        "properties": {stream: stream_block for stream in STREAM_ORDER},
        "required": list(STREAM_ORDER),
        "additionalProperties": False,
    }


REFINE_SCHEMA: dict = _build_refine_schema()


def llm_credentials_available() -> bool:
    return bool(os.getenv("OPENROUTER_API_KEY") or os.getenv("ANTHROPIC_API_KEY"))


def validate_proposal(proposal: dict, allowed_prefixes: set[str]) -> list[str]:
    errors: list[str] = []
    for stream in STREAM_ORDER:
        block = proposal.get(stream)
        if not isinstance(block, dict):
            errors.append(f"{stream}: missing block")
            continue
        for index, sub in enumerate(block.get("subtrees") or []):
            if not isinstance(sub, dict):
                errors.append(f"{stream}[{index}]: subtree must be object")
                continue
            if sub.get("framework") != "apqc":
                errors.append(f"{stream}[{index}]: framework must be apqc")
            if sub.get("function_unit") not in VALID_FUNCTION_UNITS:
                errors.append(f"{stream}[{index}]: invalid function_unit")
            prefix = sub.get("prefix")
            if not prefix or str(prefix) not in allowed_prefixes:
                errors.append(f"{stream}[{index}]: prefix not in category set")
            max_level = sub.get("max_level")
            if not isinstance(max_level, int) or max_level < 1:
                errors.append(f"{stream}[{index}]: max_level must be positive int")
    return errors


def _allowed_prefixes(categories: list[tuple[str, str]]) -> set[str]:
    ids = {cid for cid, _ in categories}
    return ids | {_to_prefix(cid) for cid in ids}


async def refine_with_llm(
    proposal: dict, categories: list[tuple[str, str]]
) -> dict:
    allowed = _allowed_prefixes(categories)
    cat_lines = "\n".join(f"- {cid}: {name}" for cid, name in categories)
    system = (
        "You refine APQC industry value-stream subtree mappings for OTS. "
        "Respond with JSON only matching the schema. "
        "framework must always be apqc. "
        f"function_unit must be one of: {sorted(VALID_FUNCTION_UNITS)}. "
        "prefix must be one of the provided category ids "
        "(use the id value, applying .0→bare-N prefix rules when appropriate). "
        "Fill empty streams when categories exist. "
        "Keep stream labels from the draft when sensible."
    )
    user = (
        f"Categories (id: name):\n{cat_lines}\n\n"
        f"Heuristic draft JSON:\n{proposal}\n"
    )
    payload, _source = await generate_json(system, user, REFINE_SCHEMA, max_tokens=4096)
    for stream in STREAM_ORDER:
        if stream in payload and isinstance(payload[stream], dict):
            payload[stream].setdefault("label", STREAM_LABELS[stream])
    errors = validate_proposal(payload, allowed)
    if errors:
        raise ValueError("; ".join(errors))
    return payload


def refine_streams_sync(
    proposal: dict, categories: list[tuple[str, str]]
) -> dict:
    try:
        return asyncio.run(refine_with_llm(proposal, categories))
    except (LlmUnavailable, ValueError, OSError, RuntimeError) as exc:
        logger.warning("LLM refine failed; keeping heuristic draft: %s", exc)
        return proposal
    except Exception as exc:  # noqa: BLE001 — never break sync on refine
        logger.warning("LLM refine failed; keeping heuristic draft: %s", exc)
        return proposal
