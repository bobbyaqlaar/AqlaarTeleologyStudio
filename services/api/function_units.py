"""Canonical function-unit identifiers shared by API + ingest validators."""

from __future__ import annotations

FUNCTION_UNIT_IDS: list[str] = [
    "sales",
    "marketing",
    "customer_care",
    "finance",
    "procurement_scm",
    "production",
    "operations",
    "hr",
    "products",
    "it",
    "networks",
]

FUNCTION_UNITS: frozenset[str] = frozenset(FUNCTION_UNIT_IDS)
