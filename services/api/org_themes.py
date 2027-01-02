"""The business values: what a goal, a purpose or an initiative can serve.

The one list of them (PB-109). `apps/web/lib/constants/org-themes.ts` adds the
colours, and `org-themes.test.ts` fails when the two differ.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class BusinessValue:
    id: str
    label: str
    description: str
    internal: bool = False  # for the client itself, not for its customers


BUSINESS_VALUES = (
    BusinessValue(
        id="revenue",
        label="Revenue",
        description="Top-line growth and monetization outcomes",
    ),
    BusinessValue(
        id="cost",
        label="Cost",
        description="Efficiency, margin, and operating expense",
    ),
    BusinessValue(
        id="cx",
        label="Customer experience",
        description="Satisfaction, loyalty, and service quality",
    ),
    BusinessValue(
        id="ttm",
        label="Time to market",
        description="Speed of delivery and change velocity",
    ),
    BusinessValue(
        id="ix",
        label="Internal - Experience",
        description="The client's own people and their systems, not their customers",
        internal=True,
    ),
    BusinessValue(
        id="risk",
        label="Enterprise risk management",
        description="Security, compliance, continuity, and other risks to the business",
        internal=True,
    ),
    BusinessValue(
        id="brand",
        label="Brand enhancement",
        description="Reputation, recognition, and trust in the market",
        internal=True,
    ),
)
ORG_THEMES: tuple[str, ...] = tuple(value.id for value in BUSINESS_VALUES)
OrgThemeId = Literal[ORG_THEMES]
EMPTY_ORG: dict[str, list[str]] = {theme: [] for theme in ORG_THEMES}

#: For a prompt: the id a model answers with, and what it stands for.
VALUES_IN_WORDS = "\n".join(
    f"- {value.id} ({value.label}): {value.description}" for value in BUSINESS_VALUES
)
