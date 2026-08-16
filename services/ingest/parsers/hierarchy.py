"""APQC hierarchy-id helpers shared by Excel and PDF parsers."""

from __future__ import annotations


def parent_id(hierarchy_id: str) -> str | None:
    parts = hierarchy_id.split(".")
    if len(parts) == 2:
        return None if parts[1] == "0" else f"{parts[0]}.0"
    return ".".join(parts[:-1])


def level(hierarchy_id: str) -> int:
    parts = hierarchy_id.split(".")
    if len(parts) == 2 and parts[1] == "0":
        return 1
    return len(parts)
