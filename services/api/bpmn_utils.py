"""BPMN task extraction helpers shared across routers."""

from __future__ import annotations

import re
from xml.etree import ElementTree as ET

TASK_TAG_RE = re.compile(r"<bpmn:task\s+([^>]*?)/?>")
_BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"


def extract_tasks(
    bpmn_xml: str,
    *,
    include_lanes: bool = False,
) -> list[dict[str, str]]:
    """Parse bpmn:task elements from XML.

    Default (include_lanes=False): fast regex → [{id, name}, ...].
    With include_lanes=True: ElementTree + lane names → [{id, name, functionUnit}, ...].
    """
    if include_lanes:
        return _extract_tasks_with_lanes(bpmn_xml)
    tasks: list[dict[str, str]] = []
    for match in TASK_TAG_RE.finditer(bpmn_xml):
        attrs = match.group(1)
        id_match = re.search(r'id="([^"]*)"', attrs)
        name_match = re.search(r'name="([^"]*)"', attrs)
        if id_match:
            tid = id_match.group(1)
            tasks.append(
                {
                    "id": tid,
                    "name": name_match.group(1) if name_match else tid,
                }
            )
    return tasks


def extract_baseline_task_units(bpmn_xml: str) -> list[tuple[str, str]]:
    """Ordered (task_name, function_unit) from baseline BPMN (lanes → units)."""
    return [
        (t["name"], t.get("functionUnit") or "operations")
        for t in extract_tasks(bpmn_xml, include_lanes=True)
    ]


def _extract_tasks_with_lanes(bpmn_xml: str) -> list[dict[str, str]]:
    root = ET.fromstring(bpmn_xml)
    process = root.find(f"{{{_BPMN_NS}}}process")
    if process is None:
        return []
    unit_by_node: dict[str, str] = {}
    lane_set = process.find(f"{{{_BPMN_NS}}}laneSet")
    if lane_set is not None:
        for lane in lane_set.findall(f"{{{_BPMN_NS}}}lane"):
            unit = lane.get("name") or "operations"
            for ref in lane.findall(f"{{{_BPMN_NS}}}flowNodeRef"):
                if ref.text:
                    unit_by_node[ref.text] = unit
    tasks: list[dict[str, str]] = []
    for task in process.findall(f"{{{_BPMN_NS}}}task"):
        tid = task.get("id") or ""
        name = task.get("name") or tid or "Step"
        tasks.append(
            {
                "id": tid,
                "name": name,
                "functionUnit": unit_by_node.get(tid, "operations"),
            }
        )
    return tasks
