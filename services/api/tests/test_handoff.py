"""Step 7 hands off a document pack and a spreadsheet of initiatives (PB-105)."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

HEADERS = {
    "X-OTS-User-Id": "handoff-owner",
    "X-OTS-User-Name": "Olga <b>Owner",
    "X-OTS-User-Role": "consultant",
}


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    from main import app

    yield TestClient(app, raise_server_exceptions=False)


class Engagement:
    """One engagement with Order to Cash and Procure to Pay loaded."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.id = self.send(
            "POST",
            "/engagements",
            {"name": "Alpha <i>& Co", "client": "Acme", "industry": "generic"},
        )["id"]
        from db import get_session
        from db_models import ValueStreamRow
        from sqlmodel import select

        with get_session() as session:
            rows = session.exec(
                select(ValueStreamRow).where(ValueStreamRow.engagement_id == self.id)
            ).all()
            for row in rows:
                row.baseline_loaded = row.type in ("o2c", "p2p")
                session.add(row)
            session.commit()

    def raw(self, verb: str, path: str, body=None, headers=HEADERS) -> httpx.Response:
        return self.client.request(verb, f"/api/v1{path}", json=body, headers=headers)

    def send(self, verb: str, path: str, body=None):
        answer = self.raw(verb, path, body)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def approve(self, stream: str, status: str = "approved") -> None:
        self.send(
            "PATCH",
            f"/engagements/{self.id}/streams/{stream}/approval",
            {"approvalStatus": status},
        )

    def row(self, stream: str, status: str, **content) -> str:
        """The stream's own target-state row, filled and set to a status."""
        rows = self.send("GET", f"/teleology/{self.id}")["rows"]
        row_id = next(
            r["id"]
            for r in rows
            if r["streamType"] == stream and not r.get("functionUnit")
        )
        base = f"/teleology/{self.id}/rows/{row_id}"
        self.send("PATCH", base, content)
        self.send("POST", f"{base}/status", {"approvalStatus": status})
        return row_id

    def initiative(self, status: str, **content) -> None:
        base = f"/solutions/{self.id}/initiatives"
        made = self.send("POST", base, {"streams": ["o2c"], **content})
        self.send("POST", f"{base}/{made['id']}/status", {"status": status})

    def edited(self, name: str, **changes) -> None:
        """A draft that is edited, and accepted after that."""
        base = f"/solutions/{self.id}/initiatives"
        made = self.send("POST", base, {"name": name, "streams": ["o2c"]})
        body = {"expectedUpdatedAt": made["updatedAt"], **changes}
        self.send("PATCH", f"{base}/{made['id']}", body)
        self.send("POST", f"{base}/{made['id']}/status", {"status": "accepted"})

    def switch_off(self, *streams: str) -> None:
        from db import get_session
        from db_models import EngagementRow

        with get_session() as session:
            row = session.get(EngagementRow, self.id)
            row.value_streams_config = [
                {**item, "enabled": item["type"] not in streams}
                for item in row.value_streams_config
            ]
            session.add(row)
            session.commit()

    def rename(self, stream: str, stream_label: str, unit: str, unit_label: str):
        """What the client calls a process and a function."""
        from db import get_session
        from db_models import EngagementRow

        with get_session() as session:
            row = session.get(EngagementRow, self.id)
            row.value_streams_config = [
                {**item, "label": stream_label} if item["type"] == stream else item
                for item in row.value_streams_config
            ]
            row.enterprise_functions = [{"id": unit, "label": unit_label}]
            session.add(row)
            session.commit()

    def pack(self, monkeypatch) -> tuple[str, str]:
        """(all the text, the watermark) of the document pack."""
        import handoff_router

        texts: list[str] = []
        marks: list[str] = []
        paragraph = handoff_router.Paragraph
        page = handoff_router.watermark_and_footer

        def spy_text(text, style):
            texts.append(text)
            return paragraph(text, style)

        def spy_page(mark, generated_at):
            marks.append(mark)
            return page(mark, generated_at)

        with monkeypatch.context() as patch:
            patch.setattr(handoff_router, "Paragraph", spy_text)
            patch.setattr(handoff_router, "watermark_and_footer", spy_page)
            answer = self.raw("GET", f"/engagements/{self.id}/handoff.pdf")
        assert answer.status_code == 200, answer.text
        assert answer.headers["content-type"] == "application/pdf"
        assert f"handoff-{self.id}.pdf" in answer.headers["content-disposition"]
        assert answer.content.startswith(b"%PDF-")
        return "\n".join(texts), marks[0]

    def sheet(self) -> list[dict[str, str]]:
        answer = self.raw("GET", f"/engagements/{self.id}/initiatives.csv")
        assert answer.status_code == 200, answer.text
        assert answer.headers["content-type"].startswith("text/csv")
        assert f"initiatives-{self.id}.csv" in answer.headers["content-disposition"]
        assert answer.content.startswith(b"\xef\xbb\xbf")
        return list(csv.DictReader(io.StringIO(answer.content.decode("utf-8-sig"))))


@pytest.fixture
def eng(client: TestClient) -> Engagement:
    return Engagement(client)


def test_the_pack_says_who_signed_off_and_is_final_only_then(eng, monkeypatch) -> None:
    eng.approve("o2c")
    eng.approve("p2p", "in_review")
    text, mark = eng.pack(monkeypatch)
    assert "Not signed off. Still to approve: Procure to Pay (in review)." in text
    assert mark == "DRAFT - NOT SIGNED OFF"
    assert "Olga &lt;b&gt;Owner (consultant)" in text

    eng.approve("p2p")
    text, mark = eng.pack(monkeypatch)
    assert "Signed off. Every process in scope is approved." in text
    assert "Not signed off" not in text
    assert mark == "CONFIDENTIAL"
    assert eng.send("GET", f"/engagements/{eng.id}/progress")["handoff"] is True

    # Approved, sent back, approved by nobody yet: the old approval is not shown.
    eng.approve("o2c", "draft")
    text, _ = eng.pack(monkeypatch)
    assert "Still to approve: Order to Cash (draft)." in text
    assert text.count("Olga &lt;b&gt;Owner (consultant)") == 1


def test_a_process_out_of_scope_is_neither_waited_for_nor_handed_off(
    eng, monkeypatch
) -> None:
    eng.approve("o2c")
    eng.row("p2p", "approved", goals=["Pay on time"])
    eng.initiative("accepted", name="Only there", streams=["p2p"])
    eng.initiative("accepted", name="In both", streams=["o2c", "p2p"])
    eng.switch_off("p2p")
    text, mark = eng.pack(monkeypatch)
    assert "Signed off. Every process in scope is approved." in text
    assert mark == "CONFIDENTIAL"
    assert "Pay on time" not in text
    assert "Only there" not in text
    assert "In both" in text
    assert [line["Initiative"] for line in eng.sheet()] == ["In both"]


def test_nothing_loaded_is_not_signed_off(eng, monkeypatch) -> None:
    eng.switch_off("o2c", "p2p")
    text, mark = eng.pack(monkeypatch)
    assert "Not signed off. No process is in scope and loaded." in text
    assert mark == "DRAFT - NOT SIGNED OFF"


def test_the_pack_holds_approved_goals_gaps_and_accepted_initiatives(
    eng, monkeypatch
) -> None:
    eng.row(
        "o2c",
        "approved",
        objectives=[
            {
                "id": "obj-1",
                "statement": "Ship <b>faster",
                "kpi": "Lead time",
                "currentValue": "9 days",
                "targetValue": "3 days",
                "horizon": "2027",
            }
        ],
        gaps=["No live stock"],
        ambitions=["Same-day answers"],
        orgAmbitions={"cost": ["Lower freight"]},
    )
    eng.row("p2p", "in_review", goals=["Not agreed yet"], gaps=["Not agreed gap"])
    eng.initiative(
        "accepted",
        name="One <b>stock view",
        narrative="Join the lists",
        horizon="now",
        functionUnits=["sales"],
        orgImpact={"cost": "Less freight"},
    )
    eng.initiative("dismissed", name="Dropped idea")
    eng.initiative("draft", name="Open idea")
    text, _ = eng.pack(monkeypatch)
    for part in (
        "Alpha &lt;i&gt;&amp; Co",
        "Ship &lt;b&gt;faster",
        "Lead time: 9 days to 3 days, by 2027",
        "No live stock",
        "Same-day answers",
        "Cost: Lower freight",
        "One &lt;b&gt;stock view",
        "Join the lists",
        "Cost: Less freight",
        "1 target-state row with content is not approved and is left out.",
        "1 draft initiative is not accepted and is left out.",
    ):
        assert part in text, part
    for part in ("Not agreed", "Dropped idea", "Open idea", "Edited after approval"):
        assert part not in text, part


def test_a_row_edited_after_its_approval_says_so(eng, monkeypatch) -> None:
    row_id = eng.row("o2c", "approved", goals=["First wording"])
    assert "Edited after approval" not in eng.pack(monkeypatch)[0]
    eng.send(
        "PATCH", f"/teleology/{eng.id}/rows/{row_id}", {"goals": ["Second wording"]}
    )
    text, _ = eng.pack(monkeypatch)
    assert "Second wording" in text
    assert "Edited after approval" in text


def test_a_process_changed_after_its_approval_says_so(eng, monkeypatch) -> None:
    from db import get_session
    from db_models import ProcessStateRow

    def store(updated_at: str) -> None:
        with get_session() as session:
            session.merge(
                ProcessStateRow(
                    engagement_id=eng.id,
                    stream_type="o2c",
                    bpmn_xml="<x/>",
                    updated_at=updated_at,
                )
            )
            session.commit()

    store("2020-01-01T00:00:00+00:00")
    eng.approve("o2c")
    assert "Edited after approval" not in eng.pack(monkeypatch)[0]
    store("2999-01-01T00:00:00+00:00")
    assert "Edited after approval, 2999-01-01" in eng.pack(monkeypatch)[0]


def test_the_last_of_two_approvals_is_the_one_shown(eng, monkeypatch) -> None:
    eng.approve("o2c")
    eng.approve("o2c", "draft")
    again = eng.raw(
        "PATCH",
        f"/engagements/{eng.id}/streams/o2c/approval",
        {"approvalStatus": "approved"},
        {**HEADERS, "X-OTS-User-Name": "Second Name"},
    )
    assert again.status_code == 200, again.text
    text, _ = eng.pack(monkeypatch)
    assert "Second Name (consultant)" in text
    assert "Olga" not in text


def test_an_empty_pack_says_it_is_empty(eng, monkeypatch) -> None:
    # Each loaded process has a target-state row, and nothing is written in it.
    assert eng.send("GET", f"/teleology/{eng.id}")["rows"]
    text, _ = eng.pack(monkeypatch)
    assert "No target-state row is approved." in text
    assert "No initiative is accepted." in text
    assert "left out" not in text
    assert eng.sheet() == []


def test_the_sheet_has_one_line_for_each_accepted_initiative(eng) -> None:
    eng.initiative(
        "accepted",
        name="Later one",
        horizon="later",
    )
    eng.initiative(
        "accepted",
        name="=HYPERLINK(1)",
        narrative="Größe, €\nsecond line",
        horizon="now",
        streams=["p2p", "o2c"],
        functionUnits=["sales", "finance"],
        consolidates=["Option A", "Option B"],
        orgImpact={"revenue": "+5%", "ttm": "-3 weeks"},
    )
    eng.initiative("draft", name="Open idea")
    eng.initiative("dismissed", name="Dropped idea")
    first, second = eng.sheet()
    assert list(first)[6:10] == [
        "Combines options",
        "Replaces",
        "Changes",
        "Revenue",
    ]
    assert first.pop("ID").startswith("init-")
    assert first == {
        "Initiative": "'=HYPERLINK(1)",
        "Summary": "Größe, €\nsecond line",
        "Horizon": "Now",
        "Processes": "Procure to Pay; Order to Cash",
        "Functions": "Sales; Finance",
        "Combines options": "Option A; Option B",
        "Replaces": "",
        "Changes": "",
        "Revenue": "'+5%",
        "Cost": "",
        "Customer experience": "",
        "Time to market": "'-3 weeks",
        "Internal - Experience": "",
        "Enterprise risk management": "",
        "Brand enhancement": "",
        "Origin": "Written by hand",
    }
    assert (second["Initiative"], second["Horizon"]) == ("Later one", "Later")


CARD = (
    Path(__file__).resolve().parents[3]
    / "apps/web/components/initiatives/initiative-card.tsx"
)
SOURCES = ["manual", "heuristic", "openrouter", "claude", "ollama", "stub"]


def _on_the_card(source: str, edited: bool) -> str:
    """The card's own words, read from its code, so the two cannot drift."""
    body = CARD.read_text().split("function sourceLabel(")[1].split("\n}")[0]
    rule = re.search(
        r'if \(source === "manual"\) \{\s*return "([^"]+)";\s*\}\s*'
        r'const from = source === "heuristic" \? "([^"]+)" : "([^"]+)";\s*'
        r"return editedByPerson \? `\$\{from\}([^`]+)` : from;",
        body,
    )
    assert rule, "the card's rule changed: change `_origin` and this test with it"
    by_hand, scores, model, changed = rule.groups()
    if source == "manual":
        return by_hand
    return (scores if source == "heuristic" else model) + (changed if edited else "")


def test_the_sheet_says_where_an_initiative_came_from_as_the_card_does(eng) -> None:
    from db import get_session
    from db_models import InitiativeRow
    from sqlmodel import select

    cases = {
        f"{source} {edited}": (source, edited)
        for source in SOURCES
        for edited in (False, True)
    }
    for name in cases:
        eng.initiative("accepted", name=name)
    with get_session() as session:
        rows = session.exec(
            select(InitiativeRow).where(InitiativeRow.engagement_id == eng.id)
        ).all()
        for row in rows:
            row.source, row.edited_by_person = cases[row.name]
            session.add(row)
        session.commit()
    origins = {line["Initiative"]: line["Origin"] for line in eng.sheet()}
    assert origins == {name: _on_the_card(*case) for name, case in cases.items()}
    assert len(set(origins.values())) == 5


def test_the_files_use_the_client_s_own_names(eng, monkeypatch) -> None:
    eng.initiative("accepted", name="One", functionUnits=["sales"])
    eng.rename("o2c", "Quote to Cash", "sales", "Commercial team")
    (line,) = eng.sheet()
    assert (line["Processes"], line["Functions"]) == (
        "Quote to Cash",
        "Commercial team",
    )
    text, _ = eng.pack(monkeypatch)
    assert "Quote to Cash (draft)" in text
    assert "Commercial team" in text


def test_both_files_say_what_an_initiative_replaces_and_changes(
    eng, monkeypatch
) -> None:
    def add(name: str) -> dict:
        return eng.send("POST", f"/inventory/{eng.id}/applications", {"name": name})

    formula, markup, plain = add("=Ledger"), add("Claims <b>& Co"), add("Plain")
    eng.initiative(
        "accepted",
        name="One",
        applications=[
            {"applicationId": plain["id"], "effect": "replaces"},
            {
                "applicationId": formula["id"],
                "effect": "changes",
                "note": "The <i>year end",
            },
            {"applicationId": markup["id"], "effect": "replaces"},
        ],
    )
    # By an edit, and without a note.
    eng.edited(
        "Two", applications=[{"applicationId": plain["id"], "effect": "changes"}]
    )
    one, two = eng.sheet()
    assert one["Replaces"] == "Plain; Claims <b>& Co"
    assert one["Changes"] == "'=Ledger (The <i>year end)"
    assert (two["Replaces"], two["Changes"]) == ("", "Plain")
    text, _ = eng.pack(monkeypatch)
    assert "\nApplications\n" in text
    assert (
        "Replaces<br/>• Plain<br/>• Claims &lt;b&gt;&amp; Co<br/>"
        "Changes<br/>• =Ledger (The &lt;i&gt;year end)"
    ) in text
    assert "\nChanges<br/>• Plain" in text

    # The name it has now, also on what was accepted before.
    eng.send(
        "PATCH",
        f"/inventory/{eng.id}/applications/{plain['id']}",
        {"name": "+Books", "expectedUpdatedAt": plain["updatedAt"]},
    )
    one, two = eng.sheet()
    assert one["Replaces"] == "'+Books; Claims <b>& Co"
    assert two["Changes"] == "'+Books"
    text, _ = eng.pack(monkeypatch)
    assert "• +Books" in text
    assert "Plain" not in text
    assert "app-" not in text


@pytest.mark.parametrize("name", ["handoff.pdf", "initiatives.csv"])
def test_only_people_on_the_engagement_get_it_and_it_is_recorded(eng, name) -> None:
    path = f"/engagements/{eng.id}/{name}"
    outsider = {**HEADERS, "X-OTS-User-Id": "handoff-outsider"}
    assert eng.raw("GET", path, headers=outsider).status_code == 404
    unknown = eng.raw("GET", f"/engagements/eng-none/{name}")
    assert unknown.status_code == 404

    def exported() -> list[dict]:
        events = eng.send("GET", f"/audit/{eng.id}")
        return [e["detail"] for e in events if e["action"] == "engagement.exported"]

    assert exported() == []
    assert eng.raw("GET", path).status_code == 200
    assert exported() == [{"format": name}]


def test_a_text_longer_than_a_page_still_makes_a_pack(eng, monkeypatch) -> None:
    names = [f"{n} " + "long" * 29 for n in range(40)]
    eng.initiative(
        "accepted",
        name="Long one",
        narrative="many words " * 1500,
        applications=[
            {
                "applicationId": eng.send(
                    "POST", f"/inventory/{eng.id}/applications", {"name": name}
                )["id"],
                "effect": "replaces",
                "note": "n" * 500,
            }
            for name in names
        ],
    )
    eng.row("o2c", "approved", goals=["goal words " * 1500])
    assert "Long one" in eng.pack(monkeypatch)[0]


def test_a_theme_that_is_not_text_does_not_stop_the_pack(eng, monkeypatch) -> None:
    # The target-state route stores any JSON under orgAmbitions.
    eng.row("o2c", "approved", orgAmbitions={"cost": [5, "Lower <b>freight"]})
    assert "Cost: 5; Lower &lt;b&gt;freight" in eng.pack(monkeypatch)[0]
