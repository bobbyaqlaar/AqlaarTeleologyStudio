from __future__ import annotations

from copy import deepcopy
from xml.etree import ElementTree as ET

try:
    from .bpmn_utils import extract_tasks
    from .linear_bpmn import render_linear_bpmn_xml
except ImportError:  # pragma: no cover - supports direct module imports in tests
    from bpmn_utils import extract_tasks
    from linear_bpmn import render_linear_bpmn_xml

_BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
_PROCESS_PREFIX = "Process_"


def is_linear_process(xml: str) -> bool:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return False

    processes = root.findall(f"{{{_BPMN_NS}}}process")
    if len(processes) != 1:
        return False

    process = processes[0]
    allowed_tags = {"laneSet", "startEvent", "endEvent", "task", "sequenceFlow"}
    if any(_local_name(child.tag) not in allowed_tags for child in process):
        return False

    starts = process.findall(f"{{{_BPMN_NS}}}startEvent")
    ends = process.findall(f"{{{_BPMN_NS}}}endEvent")
    tasks = process.findall(f"{{{_BPMN_NS}}}task")
    flows = process.findall(f"{{{_BPMN_NS}}}sequenceFlow")
    if len(starts) != 1 or len(ends) != 1 or len(flows) != len(tasks) + 1:
        return False

    nodes = starts + tasks + ends
    node_ids = [node.get("id") for node in nodes]
    if any(not node_id for node_id in node_ids):
        return False

    typed_node_ids = [node_id for node_id in node_ids if node_id is not None]
    incoming = {node_id: 0 for node_id in typed_node_ids}
    outgoing = {node_id: 0 for node_id in typed_node_ids}
    next_by_source: dict[str, str] = {}

    for flow in flows:
        source_id = flow.get("sourceRef")
        target_id = flow.get("targetRef")
        if source_id not in incoming or target_id not in incoming:
            return False
        if source_id in next_by_source:
            return False
        next_by_source[source_id] = target_id
        outgoing[source_id] += 1
        incoming[target_id] += 1

    start_id = starts[0].get("id")
    end_id = ends[0].get("id")
    if start_id is None or end_id is None:
        return False
    if incoming[start_id] != 0 or outgoing[start_id] != 1:
        return False
    if incoming[end_id] != 1 or outgoing[end_id] != 0:
        return False

    for task in tasks:
        task_id = task.get("id")
        if task_id is None:
            return False
        if incoming[task_id] != 1 or outgoing[task_id] != 1:
            return False

    seen: set[str] = set()
    current_id = start_id
    while True:
        if current_id in seen:
            return False
        seen.add(current_id)
        if current_id == end_id:
            break
        next_id = next_by_source.get(current_id)
        if next_id is None:
            return False
        current_id = next_id

    return len(seen) == len(typed_node_ids)


def tasks_ordered(xml: str) -> list[dict[str, str]]:
    tasks_with_units = extract_tasks(xml, include_lanes=True)
    try:
        ordered_ids = _ordered_task_ids(xml)
    except ValueError:
        return tasks_with_units

    task_by_id = {task["id"]: task for task in tasks_with_units}
    return [task_by_id[task_id] for task_id in ordered_ids if task_id in task_by_id]


def apply_op_to_tasks(
    tasks: list[dict[str, str]],
    op: dict[str, str | None],
) -> list[dict[str, str]]:
    updated_tasks = [dict(task) for task in tasks]
    op_name = op.get("op")

    if op_name == "add":
        name = _require_str(op, "name")
        task_id = _require_str(op, "taskId")
        insert_at = _index_after(updated_tasks, op.get("afterTaskId"))
        updated_tasks.insert(insert_at, {"id": task_id, "name": name})
        return updated_tasks

    task_id = _require_str(op, "taskId")
    task_index = _index_of_task(updated_tasks, task_id)

    if op_name == "remove":
        updated_tasks.pop(task_index)
        return updated_tasks

    if op_name == "rename":
        updated_tasks[task_index]["name"] = _require_str(op, "name")
        return updated_tasks

    if op_name == "reorder":
        after_task_id = op.get("afterTaskId")
        if after_task_id == task_id:
            return updated_tasks
        task = updated_tasks.pop(task_index)
        insert_at = _index_after(updated_tasks, after_task_id)
        updated_tasks.insert(insert_at, task)
        return updated_tasks

    raise ValueError(f"Unsupported op: {op_name}")


def rebuild_bpmn(
    stream_type: str,
    tasks: list[dict[str, str]],
    meta: dict[str, dict],
) -> str:
    return _render_linear_xml(stream_type, tasks, meta, process_name=None)


def apply_bpmn_op(
    xml: str,
    meta: dict[str, dict],
    proposal: dict[str, str | None],
) -> tuple[str, dict[str, dict]]:
    updated_meta = deepcopy(meta or {})
    op_name = proposal.get("op")
    linear = is_linear_process(xml)

    if op_name != "rename" and not linear:
        raise ValueError("Non-linear BPMN requires manual structure edits")

    if op_name == "rename" and not linear:
        return _rename_task_in_xml(
            xml, _require_str(proposal, "taskId"), _require_str(proposal, "name")
        ), updated_meta

    tasks = tasks_ordered(xml)
    stream_type = _stream_type_from_xml(xml)
    process_name = _process_name_from_xml(xml)
    operation = dict(proposal)
    if op_name == "add":
        operation["taskId"] = _next_task_id(tasks)

    updated_tasks = apply_op_to_tasks(tasks, operation)
    if op_name == "remove":
        updated_meta.pop(_require_str(operation, "taskId"), None)

    rebuilt_xml = _render_linear_xml(
        stream_type, updated_tasks, updated_meta, process_name
    )
    return rebuilt_xml, updated_meta


def _render_linear_xml(
    stream_type: str,
    tasks: list[dict[str, str]],
    meta: dict[str, dict],
    process_name: str | None,
) -> str:
    rendered_tasks: list[tuple[str, str, str]] = []
    for task in tasks:
        task_id = task["id"]
        unit = (
            (meta.get(task_id) or {}).get("functionUnit")
            or task.get("functionUnit")
            or "operations"
        )
        rendered_tasks.append((task_id, task["name"], unit))
    return render_linear_bpmn_xml(
        stream_type, rendered_tasks, process_name=process_name
    )


def _ordered_task_ids(xml: str) -> list[str]:
    root = ET.fromstring(xml)
    process = root.find(f"{{{_BPMN_NS}}}process")
    if process is None:
        raise ValueError("Missing BPMN process")

    start = process.find(f"{{{_BPMN_NS}}}startEvent")
    if start is None or not start.get("id"):
        raise ValueError("Missing start event")

    tasks = process.findall(f"{{{_BPMN_NS}}}task")
    flows = process.findall(f"{{{_BPMN_NS}}}sequenceFlow")
    next_by_source = {
        flow.get("sourceRef"): flow.get("targetRef")
        for flow in flows
        if flow.get("sourceRef") and flow.get("targetRef")
    }

    ordered_ids: list[str] = []
    current_id = start.get("id")
    seen: set[str] = set()
    task_ids = {task.get("id") for task in tasks if task.get("id")}
    while current_id:
        if current_id in seen:
            raise ValueError("Cycle detected")
        seen.add(current_id)
        if current_id in task_ids:
            ordered_ids.append(current_id)
        current_id = next_by_source.get(current_id)

    return ordered_ids


def _rename_task_in_xml(xml: str, task_id: str, name: str) -> str:
    root = ET.fromstring(xml)
    process = root.find(f"{{{_BPMN_NS}}}process")
    if process is None:
        raise ValueError("Missing BPMN process")
    for task in process.findall(f"{{{_BPMN_NS}}}task"):
        if task.get("id") == task_id:
            task.set("name", name)
            return ET.tostring(root, encoding="unicode", xml_declaration=True)
    raise ValueError(f"Missing taskId: {task_id}")


def _stream_type_from_xml(xml: str) -> str:
    root = ET.fromstring(xml)
    process = root.find(f"{{{_BPMN_NS}}}process")
    process_id = process.get("id") if process is not None else None
    if process_id and process_id.startswith(_PROCESS_PREFIX):
        return process_id[len(_PROCESS_PREFIX) :]
    if process_id:
        return process_id
    return "process"


def _process_name_from_xml(xml: str) -> str | None:
    root = ET.fromstring(xml)
    process = root.find(f"{{{_BPMN_NS}}}process")
    return process.get("name") if process is not None else None


def _next_task_id(tasks: list[dict[str, str]]) -> str:
    used_ids = {task["id"] for task in tasks}
    candidate = len(tasks) + 1
    while True:
        task_id = f"Task_{candidate}"
        if task_id not in used_ids:
            return task_id
        candidate += 1


def _index_after(tasks: list[dict[str, str]], after_task_id: str | None) -> int:
    if after_task_id is None:
        return 0
    return _index_of_task(tasks, after_task_id) + 1


def _index_of_task(tasks: list[dict[str, str]], task_id: str) -> int:
    for index, task in enumerate(tasks):
        if task["id"] == task_id:
            return index
    raise ValueError(f"Missing taskId: {task_id}")


def _require_str(op: dict[str, str | None], key: str) -> str:
    value = op.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Missing {key}")
    return value


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]
