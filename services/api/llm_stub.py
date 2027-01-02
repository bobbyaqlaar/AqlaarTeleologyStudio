"""A deterministic stand-in for a language model, for the e2e suite (PB-129).

Selected by ``OTS_LLM_PROVIDER=stub`` through ``llm.provider()``, which refuses
it outside a named dev profile. Nothing here opens a connection.

It is not a fixed reply. Most drafting routes match the reply against ids from
their own prompt and drop what does not match, so a canned answer would draft
nothing. Each function below reads the ids and labels out of the prompt it was
given and answers with those. Two rules keep it honest:

- every sentence it writes starts with ``[stub]``, so a row it left in a
  database cannot be taken for a model's opinion;
- a prompt it cannot read is a ``StubCannotAnswer``, never an empty list. The
  prompts belong to agents_router.py and gaps_router.py; reword one and
  test_llm_stub.py, which goes through the real routes, says which.
"""

from __future__ import annotations

import re
from collections.abc import Callable

MARK = "[stub]"

# A few of each is enough for a journey; one per prompt line would be 140 rows.
_FEW = 3


class StubCannotAnswer(Exception):
    """The schema is not a drafting agent's, or its prompt has changed shape."""


def _all(pattern: str, text: str, what: str) -> list[tuple[str, ...]]:
    """Every match of a two-or-more-group pattern, or an error naming ``what``."""
    found = re.findall(pattern, text, re.MULTILINE)
    if not found:
        raise StubCannotAnswer(f"the prompt lists no {what} the stub can read")
    return found


def _section(text: str, heading: str) -> str:
    """The lines after the one starting with ``heading``, up to a blank line."""
    match = re.search(rf"^{re.escape(heading)}.*\n((?:.+\n?)*)", text, re.MULTILINE)
    return match.group(1) if match else ""


def _teleology(user: str) -> dict:
    steps = _all(r"^- (.+) · function=(\S+) · systems=", user, "process steps")
    listed = re.search(r"^Function units present .*: (.+)$", user, re.MULTILINE)
    units = listed.group(1).split(", ") if listed else []
    first = steps[0][0]
    return {
        "rows": [
            {
                "functionUnit": unit,
                "goals": [f"{MARK} Shorten '{first}'", f"{MARK} Cut rework"],
                "gaps": [f"{MARK} No agreed owner for '{first}'"],
                "ambitions": [f"{MARK} Run '{first}' without hand-offs"],
                "orgAmbitions": {
                    "revenue": [f"{MARK} Bill sooner"],
                    "cost": [f"{MARK} Fewer manual steps"],
                    "cx": [f"{MARK} Fewer status calls"],
                    "ttm": [f"{MARK} Launch in weeks"],
                    "ix": [f"{MARK} One sign-on for the teams"],
                    "risk": [f"{MARK} An audit trail for each step"],
                    "brand": [f"{MARK} Keep what was promised"],
                },
            }
            for unit in [None, *units]
        ]
    }


def _exact_steps(block: str) -> list[str]:
    """The step names in one alignment block that are certainly whole.

    The prompt joins names with ", " and some names contain one ("Pricing,
    Discounting, Adjustments & Rebates Application"). A piece of such a name
    sits beside another piece: a single word, a lower-case start, or the "and"
    that ends a list. So a piece counts only when it and both its neighbours
    look like whole names. test_llm_stub.py holds this over every baseline.
    """
    listed = re.search(r"^  steps: (.+)$", block, re.MULTILINE)
    if not listed:
        return []
    pieces = listed.group(1).split(", ")
    whole = [
        bool(re.match(r"[A-Z]\S* ", p) and not re.search(r" (?:and|&) ", p))
        for p in pieces
    ]
    return [p for i, p in enumerate(pieces) if all(whole[max(i - 1, 0) : i + 2])]


def _alignment(user: str) -> list[tuple[str, list[str | None], list[str]]]:
    """(stream id, function units, exact step names) per stream in the prompt."""
    streams = []
    parts = re.split(r"^Value stream: (\S+) \(approval: .*\)$", user, flags=re.M)
    for name, body in zip(parts[1::2], parts[2::2]):
        units: list[str | None] = []
        steps: list[str] = []
        unit_parts = re.split(r"^\[(.+)\] score \d+/100", body, flags=re.M)
        for label, block in zip(unit_parts[1::2], unit_parts[2::2]):
            units.append(None if label == "STREAM-WIDE" else label)
            steps = steps or _exact_steps(block)
        if units:
            streams.append((name.lower(), units, steps))
    if not streams:
        raise StubCannotAnswer("the prompt holds no alignment picture")
    return streams


def _options(user: str) -> dict:
    stream, units, steps = _alignment(user)[0]
    shapes = [
        ("quick_win", "Tag the systems behind each step", "tag_system", "low"),
        ("strategic", "Agree one owner per step", "modify_step", "medium"),
        ("transformational", "Remove the manual hand-offs", "other", "high"),
    ]
    return {
        "options": [
            {
                "functionUnit": units[index % len(units)],
                "title": f"{MARK} {title}",
                "optionType": option_type,
                "rationale": f"{MARK} Drafted for {stream.upper()} without a model.",
                "proposedChanges": [
                    {
                        "kind": kind,
                        "description": f"{MARK} {title}",
                        "targetId": None,
                        "targetLabel": steps[index] if index < len(steps) else None,
                    }
                ],
                "impactedStepNames": steps[index : index + 1],
                "impactedClassLabels": [],
                "effort": effort,
                "impact": effort,
            }
            for index, (option_type, title, kind, effort) in enumerate(shapes)
        ]
    }


def _initiatives(user: str) -> dict:
    streams = _alignment(user)
    if len(streams) < 2:
        raise StubCannotAnswer("an initiative needs two streams in the prompt")
    titles = re.findall(
        r"^- \[\S+/\w+\] (.+) \((?:quick_win|strategic|transformational)\): ",
        user,
        re.MULTILINE,
    )
    shapes = [
        ("Share one master record", streams[:2], "now"),
        ("Automate the hand-offs", streams, "next"),
    ]
    return {
        "initiatives": [
            {
                "name": f"{MARK} {name}",
                "narrative": f"{MARK} Spans {len(spanned)} streams. Drafted without a model.",
                "streams": [stream for stream, _, _ in spanned],
                "functionUnits": [],
                "streamLinks": [
                    {
                        "streamType": stream,
                        "role": f"{MARK} Uses the shared record",
                        "stepNames": steps[:1],
                        "classLabels": [],
                    }
                    for stream, _, steps in spanned
                ],
                "consolidates": titles[index : index + 1],
                "orgImpact": {
                    "revenue": "",
                    "cost": f"{MARK} Less re-keying",
                    "cx": "",
                    "ttm": "",
                    "ix": "",
                    "risk": "",
                    "brand": "",
                },
                "horizon": horizon,
            }
            for index, (name, spanned, horizon) in enumerate(shapes)
        ]
    }


def _tags(user: str) -> dict:
    untagged = _section(user, "Untagged steps")
    steps = _all(r"^- id=(\S+) · (.+)$", untagged, "untagged steps")
    return {
        "suggestions": [
            {
                "taskId": task_id,
                "functionUnit": "operations",
                "systems": ["spreadsheet"],
                "rationale": f"{MARK} '{name}' has no owner on the map.",
            }
            for task_id, name in steps
        ]
    }


def _links(user: str) -> dict:
    classes = _all(r"^- (\S+) · (.+) · linked=.* · mapped=(?:yes|no)$", user, "classes")
    by_label = {label.casefold(): uri for uri, label in classes}
    # Both of these are absent when nothing is left to propose, which is an
    # answer and not a prompt that changed: the class list above was read.
    unlinked = re.findall(
        r"^- (\S+) · (.+)$",
        _section(user, "Unlinked BPMN steps"),
        re.MULTILINE,
    )
    # Matching by name is the honest pairing; without one, the first class.
    links = [
        {
            "classUri": by_label.get(name.casefold(), classes[0][0]),
            "taskId": task_id,
            "rationale": f"{MARK} Proposed for '{name}'.",
        }
        for task_id, name in unlinked[:_FEW]
    ]
    first_candidates = re.findall(
        r"^- class (\S+):\n    · (\S+) · .+$", user, re.MULTILINE
    )
    return {
        "bpmnLinks": links,
        "conceptMappings": [
            {
                "classUri": class_uri,
                "conceptUri": concept_uri,
                "rationale": f"{MARK} First thesaurus result for this class.",
            }
            for class_uri, concept_uri in first_candidates
        ],
    }


def _edits(user: str) -> dict:
    tasks = _all(r"^- (\S+) · (.+) · function=\S+ · systems=", user, "BPMN tasks")
    task_id, name = tasks[0]
    proposals = [
        {
            "op": "rename",
            "taskId": task_id,
            "afterTaskId": None,
            "name": f"{MARK} {name}",
            "rationale": f"{MARK} Clearer name for '{name}'.",
        }
    ]
    # On a non-linear map the route drops everything but a rename.
    if re.search(r"^Structure: linear$", user, re.MULTILINE):
        proposals.append(
            {
                "op": "add",
                "taskId": None,
                "afterTaskId": task_id,
                "name": f"{MARK} Check the hand-off",
                "rationale": f"{MARK} Nothing checks the output of '{name}'.",
            }
        )
    return {"proposals": proposals}


def _gaps(user: str) -> dict:
    steps = _all(r"^- (.+) \(id=(\S+), function=", user, "process steps")
    label, element_id = steps[0]
    return {
        "suggestions": [
            {
                "severity": "warning",
                "elementId": element_id,
                "elementLabel": label,
                "message": f"{MARK} '{label}' has no check on its output.",
            },
            {
                "severity": "info",
                "elementId": None,
                "elementLabel": None,
                "message": f"{MARK} Agree who owns each hand-off.",
            },
        ]
    }


# Keyed by the array the reply holds and the fields of its items, which is the
# contract itself. Importing the schemas instead would be a cycle: both routers
# import llm.py.
_ANSWERS: dict[tuple[str, str], Callable[[str], dict]] = {
    ("rows", "orgAmbitions"): _teleology,
    ("options", "optionType"): _options,
    ("initiatives", "streamLinks"): _initiatives,
    ("suggestions", "taskId"): _tags,
    ("suggestions", "elementId"): _gaps,
    ("bpmnLinks", "classUri"): _links,
    ("proposals", "op"): _edits,
}


def answer(system: str, user: str, schema: dict) -> dict:
    """The stub's reply to one drafting agent, or ``StubCannotAnswer``."""
    del system  # The agent is known by its schema; the instructions add nothing.
    properties = schema.get("properties", {})
    for (array, field), build in _ANSWERS.items():
        items = properties.get(array, {}).get("items", {})
        if field in items.get("properties", {}):
            return build(user)
    raise StubCannotAnswer(
        f"no drafting agent asks for {', '.join(sorted(properties)) or 'nothing'}"
    )
