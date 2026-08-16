"""Canonical value-stream identifiers for the API and ingest.

Single source of truth — import VALID_STREAMS / STREAM_TYPES / STREAM_LABELS /
validate_stream instead of copying the set in each router or ingest module.

Note: validate_stream imports FastAPI lazily so ingest can use the constants
without FastAPI installed.
"""

from __future__ import annotations

STREAM_TYPES: list[str] = ["o2c", "p2p", "c2m", "h2r", "t2r"]
VALID_STREAMS: frozenset[str] = frozenset(STREAM_TYPES)
DEFAULT_INDUSTRY = "generic"

STREAM_LABELS: dict[str, str] = {
    "o2c": "Order to Cash",
    "p2p": "Procure to Pay",
    "c2m": "Concept to Market",
    "h2r": "Hire to Retire",
    "t2r": "Trouble to Resolve",
}


def validate_stream(stream_type: str) -> str:
    """Raise HTTP 400 if stream_type is not a known value stream. Returns it."""
    if stream_type not in VALID_STREAMS:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="Invalid stream type")
    return stream_type
