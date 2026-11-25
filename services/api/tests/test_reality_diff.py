"""An unstored process is the baseline, not a list of removals."""

from reality_router import RealityStepModel, compare_to_baseline


def _step(step_id: str, name: str) -> RealityStepModel:
    return RealityStepModel(id=step_id, name=name)


def test_unstored_baseline_is_not_removed() -> None:
    baseline = [_step("a", "Accept order"), _step("b", "Ship")]
    picture, added, removed, changed = compare_to_baseline(
        baseline,
        [],
        customised=False,
    )
    assert [step.id for step in picture] == ["a", "b"]
    assert added == []
    assert removed == []
    assert changed == []


def test_stored_process_can_remove_a_baseline_step() -> None:
    baseline = [_step("a", "Accept order"), _step("b", "Ship")]
    reality = [_step("a", "Accept order")]
    picture, added, removed, changed = compare_to_baseline(
        baseline,
        reality,
        customised=True,
    )
    assert [step.id for step in picture] == ["a"]
    assert added == []
    assert removed == ["b"]
    assert changed == []
