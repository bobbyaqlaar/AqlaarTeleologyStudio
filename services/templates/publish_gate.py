"""Refuse a pack before it is copied into an engagement.

The licence text is a note. It is not a recorded verification. This is the one
verdict: engagement_pack_store asks it for the pack and for every pack it
depends on, before it writes anything.
"""

from __future__ import annotations

from services.templates.model import Pack

DRAFT = "pack is draft"
LICENCE = "licence is not verified"
MAPPING = "stream mapping is still a draft"


def publish_refusals(pack: Pack) -> list[str]:
    """Every reason the pack cannot be copied. One does not hide another."""
    reasons: list[str] = []
    if pack.status != "published":
        reasons.append(DRAFT)
    verified = pack.licence_verified_at
    if not isinstance(verified, str) or not verified.strip():
        reasons.append(LICENCE)
    if pack.mapping_draft:
        reasons.append(MAPPING)
    return reasons
