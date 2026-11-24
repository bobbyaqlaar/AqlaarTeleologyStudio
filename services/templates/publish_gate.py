"""Refuse a pack before it is copied into an engagement.

The licence text is a note. It is not a recorded verification. This function
does not take a database session, so it cannot write the pack or the
engagement. A pack that passes still is not copied: that copy is S7, and it
is not built.
"""

from __future__ import annotations

from services.templates.model import Pack

DRAFT = "pack is draft"
LICENCE = "licence is not verified"
MAPPING = "stream mapping is still a draft"


class PackNotPublishable(Exception):
    def __init__(self, reasons: list[str]) -> None:
        self.reasons = list(reasons)
        super().__init__("; ".join(self.reasons))


class CloneNotBuilt(Exception):
    """The pack passed the gate. The copy into an engagement is not built."""

    def __init__(self, pack_id: str) -> None:
        self.pack_id = pack_id
        super().__init__(pack_id)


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


def clone_pack_into_engagement(pack: Pack) -> None:
    """The clone entry. Raises before any engagement write."""
    reasons = publish_refusals(pack)
    if reasons:
        raise PackNotPublishable(reasons)
    raise CloneNotBuilt(pack.id)
