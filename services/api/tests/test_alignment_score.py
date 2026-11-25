"""Zero comments is not resolved feedback, and no goals refuse a bridge."""

from alignment_router import (
    AlignmentStreamModel,
    AlignmentUnitModel,
    ScoreBreakdownModel,
    UnitEvidenceModel,
    feedback_points,
    stream_has_goals,
)


def test_no_comments_score_zero() -> None:
    assert feedback_points(0, 0) == 0


def test_resolved_comments_score_ten() -> None:
    assert feedback_points(0, 2) == 10


def test_open_comments_reduce_the_score() -> None:
    assert feedback_points(1, 2) == 8
    assert feedback_points(6, 6) == 0


def _unit(goals: list[str]) -> AlignmentUnitModel:
    evidence = UnitEvidenceModel(
        step_count=0,
        steps_with_systems=0,
        systems=[],
        ontology_classes=0,
        bpmn_linked_classes=0,
        goal_linked_classes=0,
        open_comments=0,
        comment_count=0,
        step_names=[],
    )
    breakdown = ScoreBreakdownModel(
        goals_defined=0,
        process_evidence=0,
        system_coverage=0,
        ontology_coverage=0,
        goal_traceability=0,
        feedback_clear=0,
    )
    return AlignmentUnitModel(
        function_unit=None,
        approval_status="draft",
        goals=goals,
        gaps=[],
        ambitions=[],
        org_ambitions={},
        evidence=evidence,
        score=0,
        score_breakdown=breakdown,
    )


def test_a_stream_with_no_goals_is_refused() -> None:
    empty = AlignmentStreamModel(
        stream_type="o2c",
        approval_status="draft",
        units=[_unit([])],
    )
    recorded = AlignmentStreamModel(
        stream_type="o2c",
        approval_status="draft",
        units=[_unit(["Ship on time"])],
    )
    assert stream_has_goals(empty) is False
    assert stream_has_goals(recorded) is True
