from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from linear_bpmn import render_linear_bpmn_xml


def _subject():
    try:
        return importlib.import_module("bpmn_edit")
    except ModuleNotFoundError as exc:  # pragma: no cover - red phase helper
        pytest.fail(str(exc))


@pytest.fixture
def linear_xml() -> str:
    return render_linear_bpmn_xml(
        "o2c",
        [
            ("Task_1", "Capture order", "sales"),
            ("Task_2", "Approve order", "finance"),
        ],
        process_name="Order to Cash",
    )


@pytest.fixture
def non_linear_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">
  <bpmn:process id="Process_1" isExecutable="false">
    <bpmn:startEvent id="StartEvent_1" name="Start" />
    <bpmn:task id="Task_1" name="Capture order" />
    <bpmn:exclusiveGateway id="Gateway_1" name="Decision" />
    <bpmn:task id="Task_2" name="Approve order" />
    <bpmn:endEvent id="EndEvent_1" name="End" />
    <bpmn:sequenceFlow id="Flow_1" sourceRef="StartEvent_1" targetRef="Task_1" />
    <bpmn:sequenceFlow id="Flow_2" sourceRef="Task_1" targetRef="Gateway_1" />
    <bpmn:sequenceFlow id="Flow_3" sourceRef="Gateway_1" targetRef="Task_2" />
    <bpmn:sequenceFlow id="Flow_4" sourceRef="Task_2" targetRef="EndEvent_1" />
  </bpmn:process>
</bpmn:definitions>
"""


def test_tasks_ordered_returns_lane_units_in_sequence(linear_xml: str) -> None:
    subject = _subject()

    assert subject.is_linear_process(linear_xml) is True
    assert subject.tasks_ordered(linear_xml) == [
        {"id": "Task_1", "name": "Capture order", "functionUnit": "sales"},
        {"id": "Task_2", "name": "Approve order", "functionUnit": "finance"},
    ]


def test_rename_updates_name(linear_xml: str) -> None:
    subject = _subject()

    updated_xml, updated_meta = subject.apply_bpmn_op(
        linear_xml,
        {"Task_1": {"functionUnit": "sales"}},
        {"op": "rename", "taskId": "Task_1", "name": "Capture customer order"},
    )

    assert subject.tasks_ordered(updated_xml)[0]["name"] == "Capture customer order"
    assert updated_meta == {"Task_1": {"functionUnit": "sales"}}


def test_remove_drops_task_and_meta(linear_xml: str) -> None:
    subject = _subject()

    updated_xml, updated_meta = subject.apply_bpmn_op(
        linear_xml,
        {
            "Task_1": {"functionUnit": "sales"},
            "Task_2": {"functionUnit": "finance"},
        },
        {"op": "remove", "taskId": "Task_1"},
    )

    assert [task["id"] for task in subject.tasks_ordered(updated_xml)] == ["Task_2"]
    assert updated_meta == {"Task_2": {"functionUnit": "finance"}}


def test_add_after_inserts(linear_xml: str) -> None:
    subject = _subject()

    updated_xml, updated_meta = subject.apply_bpmn_op(
        linear_xml,
        {"Task_1": {"functionUnit": "sales"}},
        {"op": "add", "name": "Validate credit hold", "afterTaskId": "Task_1"},
    )

    assert [task["name"] for task in subject.tasks_ordered(updated_xml)] == [
        "Capture order",
        "Validate credit hold",
        "Approve order",
    ]
    assert updated_meta == {"Task_1": {"functionUnit": "sales"}}


def test_reorder_moves_task(linear_xml: str) -> None:
    subject = _subject()

    updated_xml, _updated_meta = subject.apply_bpmn_op(
        linear_xml,
        {},
        {"op": "reorder", "taskId": "Task_2", "afterTaskId": None},
    )

    assert [task["id"] for task in subject.tasks_ordered(updated_xml)] == [
        "Task_2",
        "Task_1",
    ]


def test_bad_task_id_raises(linear_xml: str) -> None:
    subject = _subject()

    with pytest.raises(ValueError, match="Missing taskId"):
        subject.apply_op_to_tasks(
            subject.tasks_ordered(linear_xml),
            {"op": "remove", "taskId": "Task_missing"},
        )


def test_rebuild_bpmn_uses_meta_units_with_operations_fallback() -> None:
    subject = _subject()

    rebuilt_xml = subject.rebuild_bpmn(
        "o2c",
        [
            {"id": "Task_1", "name": "Capture order"},
            {"id": "Task_2", "name": "Approve order"},
        ],
        {"Task_1": {"functionUnit": "sales"}},
    )

    assert subject.tasks_ordered(rebuilt_xml) == [
        {"id": "Task_1", "name": "Capture order", "functionUnit": "sales"},
        {"id": "Task_2", "name": "Approve order", "functionUnit": "operations"},
    ]


def test_non_linear_structure_op_rejected(non_linear_xml: str) -> None:
    subject = _subject()

    assert subject.is_linear_process(non_linear_xml) is False
    with pytest.raises(ValueError, match="Non-linear BPMN"):
        subject.apply_bpmn_op(
            non_linear_xml,
            {},
            {"op": "remove", "taskId": "Task_1"},
        )
