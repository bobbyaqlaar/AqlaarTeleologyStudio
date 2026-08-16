"""Generate BPMN 2.0 XML from an ordered actor-method step sequence.

Delegates to shared linear_bpmn so layout matches baseline ingest emit.
"""

from __future__ import annotations

import re

from linear_bpmn import render_linear_bpmn_xml


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "_", text)


def generate_bpmn(stream: str, steps: list[dict]) -> str:
    """steps: ordered [{id, name, function_unit}]. Returns BPMN XML (str)."""
    tasks = [
        (
            f"Step_{_safe(s['id'])}",
            s.get("name") or s["id"],
            s.get("function_unit") or "operations",
        )
        for s in steps
    ]
    return render_linear_bpmn_xml(stream, tasks)
