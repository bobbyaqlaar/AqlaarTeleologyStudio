"""Emit a BPMN 2.0 XML workflow diagram for a value stream.

Sequential flow of process-level tasks (same chain as ots:precedes in the
TTL emitter), one lane per function unit. Uses shared linear_bpmn renderer.
"""

from __future__ import annotations

import re
from pathlib import Path
from xml.etree import ElementTree as ET

from services.api.linear_bpmn import render_linear_bpmn
from services.ingest.models import ProcessElement, StreamMapping
from services.ingest.selection import leaf_level_elements, select


def _task_id(element: ProcessElement) -> str:
    return "Task_" + re.sub(r"[^A-Za-z0-9]", "_", element.id)


def emit(
    stream: StreamMapping,
    elements: list[ProcessElement],
    out_path: Path,
) -> None:
    tasks: list[tuple[str, str, str]] = []
    for subtree in stream.subtrees:
        selected = leaf_level_elements(subtree, select(subtree, elements))
        for element in selected:
            tasks.append((_task_id(element), element.name, subtree.function_unit))

    definitions = render_linear_bpmn(
        stream.stream,
        tasks,
        process_name=stream.label,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(definitions).write(out_path, xml_declaration=True, encoding="UTF-8")
