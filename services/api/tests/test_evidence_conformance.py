"""Deterministic conformance: what the log confirms, and what neither side has.

PB-096 slice 1. Exact id or normalised label only — a synonym is slice 4, and
every finding says which matcher produced it so a rule is never mistaken for a
semantic candidate.
"""

from __future__ import annotations

from evidence_conformance import conformance_findings

STEPS = [
    {"id": "Task_1", "name": "Receive order"},
    {"id": "Task_2", "name": "Check credit"},
    {"id": "Task_3", "name": "Ship goods"},
]


def _by_type(findings) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for finding in findings:
        grouped.setdefault(finding.finding_type, []).append(finding.subject)
    return {key: sorted(value) for key, value in grouped.items()}


def test_a_matching_label_confirms_the_step() -> None:
    findings = conformance_findings(["Receive order"], STEPS)
    confirms = [f for f in findings if f.finding_type == "confirms"]

    assert [f.subject for f in confirms] == ["Receive order"]
    assert confirms[0].step_id == "Task_1"
    assert confirms[0].matcher == "exact"
    assert confirms[0].confidence == 1.0


def test_an_activity_with_no_step_is_missing_in_the_template() -> None:
    grouped = _by_type(conformance_findings(["Chase payment"], STEPS))
    assert "Chase payment" in grouped["missing_in_template"]


def test_a_step_no_activity_matches_is_missing_in_the_system() -> None:
    grouped = _by_type(conformance_findings(["Receive order"], STEPS))
    assert grouped["missing_in_system"] == ["Check credit", "Ship goods"]


def test_a_step_id_matches_as_well_as_a_label() -> None:
    findings = conformance_findings(["Task_2"], STEPS)
    confirms = [f for f in findings if f.finding_type == "confirms"]
    assert confirms[0].step_id == "Task_2"


def test_a_label_matches_regardless_of_case_and_spacing() -> None:
    findings = conformance_findings(["  receive   ORDER "], STEPS)
    confirms = [f for f in findings if f.finding_type == "confirms"]
    assert confirms[0].step_id == "Task_1"


def test_a_synonym_is_not_a_match_in_this_slice() -> None:
    grouped = _by_type(conformance_findings(["Goods despatch"], STEPS))
    assert "Goods despatch" in grouped["missing_in_template"]
    assert "Ship goods" in grouped["missing_in_system"]


def test_an_empty_log_against_a_process_is_every_step_missing() -> None:
    grouped = _by_type(conformance_findings([], STEPS))
    assert grouped["missing_in_system"] == [
        "Check credit",
        "Receive order",
        "Ship goods",
    ]
    assert "confirms" not in grouped


def test_an_empty_process_makes_every_activity_missing_in_the_template() -> None:
    grouped = _by_type(conformance_findings(["Receive order"], []))
    assert grouped["missing_in_template"] == ["Receive order"]
    assert "missing_in_system" not in grouped


def test_nothing_on_either_side_is_no_findings() -> None:
    assert conformance_findings([], []) == []


def test_a_repeated_activity_is_one_finding() -> None:
    findings = conformance_findings(
        ["Receive order", "Receive order", "receive order"], STEPS
    )
    confirms = [f for f in findings if f.finding_type == "confirms"]
    assert len(confirms) == 1


def test_a_step_with_no_name_is_matched_by_id_only() -> None:
    steps = [{"id": "Task_9", "name": ""}]
    grouped = _by_type(conformance_findings(["Task_9"], steps))
    assert grouped == {"confirms": ["Task_9"]}


def test_every_finding_explains_itself() -> None:
    findings = conformance_findings(["Receive order", "Chase payment"], STEPS)
    for finding in findings:
        assert finding.explanation
        assert finding.matcher == "exact"
        assert finding.confidence == 1.0
