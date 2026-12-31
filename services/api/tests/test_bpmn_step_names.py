"""PB-171: a step's name is read the way an XML parser reads it, everywhere."""

from __future__ import annotations

import random
import time
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import quoteattr

import pytest
from fastapi.testclient import TestClient

from bpmn_utils import element_names, extract_tasks

BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"
TASK = f"{{{BPMN}}}task"
BASELINES = Path(__file__).resolve().parents[3] / "data" / "baselines"
HEADERS = {"X-OTS-Role": "consultant"}

#: What a name is made of. Some pieces look like an entity and are not one.
PIECES = [
    *("&", "<", ">", '"', "'", "/", ";", "#", "="),
    *("&amp;", "&lt;", "&#38;", "&copy", "/>", 'name="x"'),
    *("Order", "Größe", "请求", "é", "10", " ", "  "),
]


def _process(attributes: list[str]) -> str:
    tasks = "".join(f"<bpmn:task {item} />" for item in attributes)
    return (
        f'<bpmn:definitions xmlns:bpmn="{BPMN}"><bpmn:process id="p">'
        f"{tasks}</bpmn:process></bpmn:definitions>"
    )


def _parsed(xml: str) -> list[dict[str, str]]:
    """The oracle: every task as the standard library's parser reads it."""
    return [
        {"id": task.get("id"), "name": task.get("name", task.get("id"))}
        for task in ET.fromstring(xml).iter(TASK)
    ]


@pytest.mark.parametrize("seed", range(20))
def test_any_name_is_read_as_a_parser_reads_it(seed: int) -> None:
    chance = random.Random(seed)
    names = ["".join(chance.choices(PIECES, k=chance.randint(1, 8))) for _ in range(50)]
    xml = _process(
        [f"id={quoteattr(f'T{i}&')} name={quoteattr(n)}" for i, n in enumerate(names)]
    )
    assert [task["name"] for task in _parsed(xml)] == names
    assert extract_tasks(xml) == _parsed(xml)


@pytest.mark.parametrize(
    "attributes",
    [
        'id="T" name="Check &#38; file"',
        'id="T" name="Check &#x26; file"',
        'id="T" name="Quantity > 10"',
        'name="Name first" id="T"',
        'id="T"',
        'id="T" name=""',
        "id='T' name='Say \"yes\"'",
        'id = "T" name = "Spaces"',
        'xmlns:x="urn:x" x:id="Other" x:name="Other" id="T" name="Own"',
        'id="T" name="Own" xmlns:x="urn:x" x:id="Other" x:name="Other"',
        'id="T" name="Two\nlines"',
        'id="T"\n  name="On its own line"',
    ],
)
def test_other_ways_to_write_it(attributes: str) -> None:
    xml = _process([attributes, 'id="Next" name="Next"'])
    assert len(_parsed(xml)) == 2
    assert extract_tasks(xml) == _parsed(xml)


def test_every_shipped_process_is_read_as_a_parser_reads_it() -> None:
    files = sorted(BASELINES.rglob("*.bpmn"))
    with_entity = 0
    for path in files:
        xml = path.read_text(encoding="utf-8")
        assert extract_tasks(xml) == _parsed(xml), path
        with_entity += "&amp;" in xml
    assert len(files) >= 65
    assert with_entity >= 4


def test_both_readings_of_a_process_give_the_same_names() -> None:
    xml = _process(['id="A" name="Check &amp; file"', 'id="B" name="R&amp;amp;D"'])
    names = [task["name"] for task in extract_tasks(xml)]
    assert names == ["Check & file", "R&amp;D"]
    assert names == [t["name"] for t in extract_tasks(xml, include_lanes=True)]


@pytest.mark.parametrize(
    "broken",
    [
        "<bpmn:task a " * 8000,
        '<bpmn:task a="' * 8000,
        f"<bpmn:task {' ' * 80000}",
        f"<bpmn:task {'a' * 80000}>",
    ],
    ids=["never closed", "odd quotes", "spaces", "one long word"],
)
def test_a_broken_diagram_does_not_keep_the_api_busy(broken: str) -> None:
    """A saved diagram is not checked, and this runs on the event loop.

    Milliseconds in linear time, and over 10 seconds each in quadratic time.
    """
    start = time.process_time()
    assert extract_tasks(broken) == []
    assert element_names(broken) == {}
    assert time.process_time() - start < 2


def test_a_concept_in_use_names_the_step_as_it_is(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import ontology_router

    xml = _process(['id="A" name="R&amp;amp;D"'])
    monkeypatch.setattr(ontology_router, "_process_xml", lambda *args: xml)
    use = ontology_router._concept_use(
        "eng", "o2c", "urn:c", [(ontology_router._STEP, "A")]
    )
    assert [names for _, _, names in use.kinds] == [["R&amp;D"]]


def test_the_pdf_export_prints_the_name_and_not_what_it_would_do(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """reportlab reads its text as markup, and an open tag stops the export."""
    import export_router
    from db import get_session, now_iso
    from db_models import ProcessStateRow
    from main import app

    client = TestClient(app, raise_server_exceptions=False)
    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-171", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    eng = created.json()["id"]
    name = "Check & file <b>today"
    with get_session() as session:
        session.merge(
            ProcessStateRow(
                engagement_id=eng,
                stream_type="o2c",
                bpmn_xml=_process([f'id="T" name={quoteattr(name)}']),
                updated_at=now_iso(),
            )
        )
        session.commit()

    printed: list[str] = []
    paragraph = export_router.Paragraph

    def spy(text, style):
        made = paragraph(text, style)
        printed.append(made.getPlainText())
        return made

    monkeypatch.setattr(export_router, "Paragraph", spy)
    reply = client.get(f"/api/v1/engagements/{eng}/export.pdf", headers=HEADERS)
    assert reply.status_code == 200, reply.text
    assert reply.content.startswith(b"%PDF-")
    assert name in printed
