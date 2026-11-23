"""Shared straight-line BPMN 2.0 XML renderer (lanes + DI).

Used by baseline ingest emit and actor–method process-model generation so
geometry and namespaces stay in one place. Lives under services/api so the
API Docker image can import it; ingest imports via services.api.linear_bpmn.
"""

from __future__ import annotations

from xml.etree import ElementTree as ET

BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
BPMNDI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
DC_NS = "http://www.omg.org/spec/DD/20100524/DC"
DI_NS = "http://www.omg.org/spec/DD/20100524/DI"

TASK_W, TASK_H, GAP_X, LANE_H, START_X = 140, 70, 60, 130, 180


def render_linear_bpmn(
    stream_id: str,
    tasks: list[tuple[str, str, str]],
    *,
    process_name: str | None = None,
) -> ET.Element:
    """Build a definitions Element.

    tasks: ordered (task_id, name, function_unit). Empty list → Start→End only.
    """
    for prefix, uri in (
        ("bpmn", BPMN_NS),
        ("bpmndi", BPMNDI_NS),
        ("dc", DC_NS),
        ("di", DI_NS),
    ):
        ET.register_namespace(prefix, uri)

    lanes = list(dict.fromkeys(unit for _, _, unit in tasks)) or ["operations"]

    definitions = ET.Element(
        f"{{{BPMN_NS}}}definitions",
        {"id": f"Defs_{stream_id}", "targetNamespace": "http://ots.local/bpmn"},
    )
    process_attrs: dict[str, str] = {
        "id": f"Process_{stream_id}",
        "isExecutable": "false",
    }
    if process_name:
        process_attrs["name"] = process_name
    process = ET.SubElement(definitions, f"{{{BPMN_NS}}}process", process_attrs)

    lane_set = ET.SubElement(process, f"{{{BPMN_NS}}}laneSet", {"id": "LaneSet_1"})
    lane_nodes: dict[str, ET.Element] = {}
    for unit in lanes:
        lane_nodes[unit] = ET.SubElement(
            lane_set, f"{{{BPMN_NS}}}lane", {"id": f"Lane_{unit}", "name": unit}
        )

    def lane_ref(unit: str, node_id: str) -> None:
        ET.SubElement(lane_nodes[unit], f"{{{BPMN_NS}}}flowNodeRef").text = node_id

    start_id, end_id = "StartEvent_1", "EndEvent_1"
    ET.SubElement(
        process, f"{{{BPMN_NS}}}startEvent", {"id": start_id, "name": "Start"}
    )
    lane_ref(lanes[0], start_id)

    node_ids = [start_id]
    for task_id, name, unit in tasks:
        ET.SubElement(process, f"{{{BPMN_NS}}}task", {"id": task_id, "name": name})
        lane_ref(unit, task_id)
        node_ids.append(task_id)

    ET.SubElement(process, f"{{{BPMN_NS}}}endEvent", {"id": end_id, "name": "End"})
    lane_ref(lanes[-1], end_id)
    node_ids.append(end_id)

    for index, (source, target) in enumerate(zip(node_ids, node_ids[1:]), start=1):
        ET.SubElement(
            process,
            f"{{{BPMN_NS}}}sequenceFlow",
            {"id": f"Flow_{index}", "sourceRef": source, "targetRef": target},
        )

    diagram = ET.SubElement(
        definitions, f"{{{BPMNDI_NS}}}BPMNDiagram", {"id": "Diagram_1"}
    )
    plane = ET.SubElement(
        diagram,
        f"{{{BPMNDI_NS}}}BPMNPlane",
        {"id": "Plane_1", "bpmnElement": f"Process_{stream_id}"},
    )
    lane_y = {unit: 40 + index * LANE_H for index, unit in enumerate(lanes)}
    positions: dict[str, tuple[float, float, float, float]] = {}

    x = float(START_X)
    positions[start_id] = (x, lane_y[lanes[0]] + LANE_H / 2 - 18, 36, 36)
    x += 36 + GAP_X
    for task_id, _name, unit in tasks:
        positions[task_id] = (x, lane_y[unit] + (LANE_H - TASK_H) / 2, TASK_W, TASK_H)
        x += TASK_W + GAP_X
    positions[end_id] = (x, lane_y[lanes[-1]] + LANE_H / 2 - 18, 36, 36)

    for node_id, (nx, ny, width, height) in positions.items():
        shape = ET.SubElement(
            plane,
            f"{{{BPMNDI_NS}}}BPMNShape",
            {"id": f"{node_id}_di", "bpmnElement": node_id},
        )
        ET.SubElement(
            shape,
            f"{{{DC_NS}}}Bounds",
            {"x": str(nx), "y": str(ny), "width": str(width), "height": str(height)},
        )

    for index, (source, target) in enumerate(zip(node_ids, node_ids[1:]), start=1):
        edge = ET.SubElement(
            plane,
            f"{{{BPMNDI_NS}}}BPMNEdge",
            {"id": f"Flow_{index}_di", "bpmnElement": f"Flow_{index}"},
        )
        sx, sy, sw, sh = positions[source]
        tx, ty, _, th = positions[target]
        ET.SubElement(
            edge, f"{{{DI_NS}}}waypoint", {"x": str(sx + sw), "y": str(sy + sh / 2)}
        )
        ET.SubElement(
            edge, f"{{{DI_NS}}}waypoint", {"x": str(tx), "y": str(ty + th / 2)}
        )

    return definitions


def render_linear_bpmn_xml(
    stream_id: str,
    tasks: list[tuple[str, str, str]],
    *,
    process_name: str | None = None,
) -> str:
    """Return BPMN XML string (with XML declaration)."""
    definitions = render_linear_bpmn(stream_id, tasks, process_name=process_name)
    return ET.tostring(definitions, encoding="unicode", xml_declaration=True)
