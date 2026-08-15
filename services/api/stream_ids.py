"""Canonical value-stream identifiers for the API.

Single source of truth — import VALID_STREAMS / STREAM_TYPES / validate_stream
instead of copying the set in each router.
"""

from __future__ import annotations

from fastapi import HTTPException

STREAM_TYPES: list[str] = ["o2c", "p2p", "c2m", "h2r", "t2r"]
VALID_STREAMS: frozenset[str] = frozenset(STREAM_TYPES)


def validate_stream(stream_type: str) -> str:
    """Raise HTTP 400 if stream_type is not a known value stream. Returns it."""
    if stream_type not in VALID_STREAMS:
        raise HTTPException(status_code=400, detail="Invalid stream type")
    return stream_type
