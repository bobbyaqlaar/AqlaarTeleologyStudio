"""A fixture step id is not a step in this process."""

from process_targets import apply_message, bpmn_step_status


def test_a_blank_target_is_unmapped() -> None:
    assert bpmn_step_status("", {"Task_3_4_1_1"}) == "unmapped"
    assert bpmn_step_status("  ", {"Task_3_4_1_1"}) == "unmapped"


def test_a_fixture_id_is_not_ready_when_the_process_has_no_steps() -> None:
    assert bpmn_step_status("Task_validate", set()) == "conflict"


def test_a_fixture_id_does_not_match_a_real_step() -> None:
    assert bpmn_step_status("Task_credit", {"Task_9_2_1_3"}) == "conflict"


def test_a_real_step_id_is_ready() -> None:
    assert bpmn_step_status("Task_9_2_1_3", {"Task_9_2_1_3"}) == "ready"


def test_nothing_applied_is_not_a_completed_import() -> None:
    assert apply_message(0, "o2c").startswith("Nothing applied.")
    assert "Applied 1" in apply_message(1, "o2c")
