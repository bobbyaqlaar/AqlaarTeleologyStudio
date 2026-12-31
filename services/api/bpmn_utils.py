"""BPMN task extraction helpers shared across routers."""

from __future__ import annotations

import html
import re
from xml.etree import ElementTree as ET

# A name may hold a ">", which does not end the tag. Stopping at a "<", and reading
# a word from its start only, keeps the time linear when the text is broken.
_ATTRIBUTES = r"""\s((?:[^<>"']|"[^"]*"|'[^']*')*)>"""
TASK_TAG_RE = re.compile("<bpmn:task" + _ATTRIBUTES)
_ELEMENT_TAG_RE = re.compile(r"<bpmn:\w+" + _ATTRIBUTES)
_ATTRIBUTE_RE = re.compile(r"""(?<![\w:.-])([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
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
    return _named(TASK_TAG_RE, bpmn_xml)


def element_names(bpmn_xml: str) -> dict[str, str]:
    """The name of every element by id, whatever its type.

    `extract_tasks` lists plain tasks. A step changed to, say, a user task is
    still on the map, and still has its tags.
    """
    return {item["id"]: item["name"] for item in _named(_ELEMENT_TAG_RE, bpmn_xml)}


def _named(tag: re.Pattern[str], bpmn_xml: str) -> list[dict[str, str]]:
    named: list[dict[str, str]] = []
    for match in tag.finditer(bpmn_xml):
        found = {
            # XML reads a line break in an attribute as a space.
            key: html.unescape(re.sub(r"[\t\r\n]", " ", double or single))
            for key, double, single in _ATTRIBUTE_RE.findall(match.group(1))
        }
        if "id" in found:
            named.append({"id": found["id"], "name": found.get("name", found["id"])})
    return named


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
