"""PB-157 — a recreated Keycloak container gives each demo user the same id."""

from __future__ import annotations

import json
from pathlib import Path

REALM = Path(__file__).resolve().parents[3] / "infra/keycloak/ots-realm.json"

# Participant records, `people` rows and audit events hold these. Without an id
# in the file, each new container makes one up and those records match nobody.
USER_IDS = {
    "alex": "e8a3d01e-1f80-46bc-bb33-75d8bb6ab1a2",
    "jordan": "3dbfbfcb-2157-47ac-be3e-d0b87624afa1",
}


def test_every_realm_user_keeps_a_fixed_id() -> None:
    users = json.loads(REALM.read_text())["users"]
    assert [(user["username"], user.get("id")) for user in users] == list(
        USER_IDS.items()
    ), (
        "a user in infra/keycloak/ots-realm.json has no id, a new one or a changed "
        "one. Changing an id takes that person off their engagements when the "
        "container is recreated. For a new user, add an id there and here"
    )
    assert len(set(USER_IDS.values())) == len(USER_IDS), "two users share an id"
