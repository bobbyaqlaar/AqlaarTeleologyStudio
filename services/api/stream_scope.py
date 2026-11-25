"""Whether a configured stream is in the workshop.

A missing config, or a stream with no ``enabled`` key, stays on. ``enabled``
false is off. Callers must not treat a missing list as "none enabled".
"""

from __future__ import annotations

from typing import Any


def stream_is_enabled(config: list[Any] | None, stream_type: str) -> bool:
    if not config:
        return True
    for item in config:
        if isinstance(item, dict) and item.get("type") == stream_type:
            return bool(item.get("enabled", True))
    return True


def enabled_stream_types(config: list[Any] | None, stream_types: list[str]) -> set[str]:
    return {stream_type for stream_type in stream_types if stream_is_enabled(config, stream_type)}
