"""Whether a BPMN id is a step in this process.

A blank target, an id that is not in the process, and an id that is in the
process are three different facts. A label is not a substitute for the id.
"""

from __future__ import annotations


def bpmn_step_status(target_field: str, task_ids: set[str]) -> str:
    if not target_field.strip():
        return "unmapped"
    if target_field not in task_ids:
        return "conflict"
    return "ready"


def apply_message(applied: int, stream_type: str) -> str:
    if applied <= 0:
        return "Nothing applied. No mapped step is in this stream's process."
    return (
        f"Applied {applied} live value(s) to "
        f"{stream_type.upper()} process metadata. "
        "Consultant validation still required in Process and Ontology."
    )
