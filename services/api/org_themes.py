"""Org-ambition theme keys shared by teleology, alignment, and agents."""

from __future__ import annotations

ORG_THEMES: tuple[str, ...] = ("revenue", "cost", "cx", "ttm")
EMPTY_ORG: dict[str, list[str]] = {theme: [] for theme in ORG_THEMES}
