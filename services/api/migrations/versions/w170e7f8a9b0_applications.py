"""a client's applications, one for each step tag there was (PB-108)

Step tags are not changed: an application takes the id its tag has. Only the
name is known, so nothing else is filled in. The names are frozen here, so a
later change to the vendor list does not change what this migration did.

Going back drops the table. The tags stay, and the older version shows a
client's own application as its id.

Revision ID: w170e7f8a9b0
Revises: v160d6e7f8a9
Create Date: 2027-01-01 00:00:00.000000

"""

from __future__ import annotations

from datetime import datetime, timezone
from itertools import count

import sqlalchemy as sa
from alembic import op

revision = "w170e7f8a9b0"
down_revision = "v160d6e7f8a9"
branch_labels = None
depends_on = None

VENDOR_NAMES = {
    "sap-erp": "SAP S/4HANA",
    "oracle-erp": "Oracle ERP Cloud",
    "netsuite": "NetSuite",
    "salesforce": "Salesforce",
    "dynamics": "Microsoft Dynamics 365",
    "hubspot": "HubSpot",
    "workday": "Workday",
    "successfactors": "SAP SuccessFactors",
    "servicenow": "ServiceNow",
    "jira": "Jira",
    "coupa": "Coupa",
    "ariba": "SAP Ariba",
    "zuora": "Zuora",
    "stripe": "Stripe",
    "amdocs": "Amdocs (BSS)",
    "netcracker": "Netcracker (OSS)",
    "custom": "Custom / in-house",
    "spreadsheet": "Spreadsheets / manual",
}

#: The old route took text of any length, and an index entry has a limit. A
#: longer tag stays on its step and reads as a removed application.
MAX_ID_BYTES = 1000

USED_TAGS = """
SELECT DISTINCT p.engagement_id, t.tag
FROM process_states p
CROSS JOIN LATERAL jsonb_each(
  CASE WHEN jsonb_typeof(p.element_meta) = 'object'
       THEN p.element_meta ELSE '{}'::jsonb END) AS step(id, meta)
CROSS JOIN LATERAL jsonb_array_elements_text(
  CASE WHEN jsonb_typeof(step.meta -> 'systems') = 'array'
       THEN step.meta -> 'systems' ELSE '[]'::jsonb END) AS t(tag)
WHERE octet_length(t.tag) <= :longest
"""

# Any clash is skipped, so the database alone decides which names are equal.
ADD = """
INSERT INTO applications
  (engagement_id, id, name, in_use_since_approximate, created_at, updated_at)
VALUES (:engagement_id, :id, :name, false, :now, :now)
ON CONFLICT DO NOTHING
"""


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column(
            "engagement_id",
            sa.String(),
            sa.ForeignKey("engagements.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("owner_function", sa.String(), nullable=True),
        sa.Column("owner_contact", sa.String(), nullable=True),
        sa.Column("origin", sa.String(), nullable=True),
        sa.Column("in_use_since", sa.Date(), nullable=True),
        sa.Column("in_use_since_approximate", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
    )
    op.create_index(
        "uq_applications_name",
        "applications",
        ["engagement_id", sa.text("lower(name)")],
        unique=True,
    )
    _add_used()


def _add_used() -> None:
    connection = op.get_bind()
    now = datetime.now(timezone.utc).isoformat()
    used = connection.execute(sa.text(USED_TAGS), {"longest": MAX_ID_BYTES})
    # Vendors first: a vendor's name belongs to its own id.
    for engagement_id, tag in sorted(
        used.all(), key=lambda pair: (pair.tag not in VENDOR_NAMES, *pair)
    ):
        name = VENDOR_NAMES.get(tag) or " ".join(tag.split())
        if not name:
            continue
        for n in count(1):
            added = connection.execute(
                sa.text(ADD),
                {
                    "engagement_id": engagement_id,
                    "id": tag,
                    "name": name if n == 1 else f"{name} ({n})",
                    "now": now,
                },
            )
            if added.rowcount:
                break


def downgrade() -> None:
    op.drop_table("applications")
