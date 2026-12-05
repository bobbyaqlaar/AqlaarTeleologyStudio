"""Every reusable workflow this repo calls must exist in this repo.

GitHub refuses to load a workflow whose called reusable workflow is missing, and
it refuses the file whole: every job in it — the gates included — then never
runs, and nothing reports that. `.github/workflows/ci-python-fastapi.yml` carried
`uses: ./.github/workflows/eval-ttft-live.yml` against a file this repository
does not have, so ruff, `kg check`, the RFC gate and the API suite had never run
on `main`. This test is the guard for that class of defect.

Text-scanned rather than yaml-parsed, the way `test_governance_ci.py` scans the
same files: PyYAML is not in `services/api/requirements.txt`, and a guard must
not depend on a package the gate's own environment does not declare.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"

# `uses: ./something` — a reusable workflow or action resolved inside THIS
# checkout, so this checkout can be asked whether it exists. A `uses:` naming
# `owner/repo@ref` is resolved by GitHub against another repository and is not
# ours to assert on.
LOCAL_USES = re.compile(r"""^\s*(?:-\s*)?uses:\s*['"]?(\./[^\s'"#]+)""")


def local_workflow_refs() -> list[tuple[Path, int, str]]:
    """(workflow file, line number, referenced path) for every local `uses:`."""
    refs: list[tuple[Path, int, str]] = []
    # Both suffixes: GitHub loads `.yaml` as readily as `.yml`, so a scan of
    # only one of them would be a hole in the guard rather than a tighter scope.
    paths = sorted(set(WORKFLOW_DIR.glob("*.yml")) | set(WORKFLOW_DIR.glob("*.yaml")))
    for workflow in paths:
        lines = workflow.read_text(encoding="utf-8").splitlines()
        for lineno, line in enumerate(lines, start=1):
            if line.lstrip().startswith("#"):
                continue
            match = LOCAL_USES.match(line)
            if match is not None:
                refs.append((workflow, lineno, match.group(1)))
    return refs


def test_every_called_workflow_exists() -> None:
    refs = local_workflow_refs()

    # `check-that-fires-on-everything`: a walk that collected nothing passes the
    # membership assertion below vacuously and would keep passing if the
    # directory moved or the pattern stopped matching. Prove the scan found the
    # calls before asking whether they resolve.
    assert WORKFLOW_DIR.is_dir(), f"not a directory: {WORKFLOW_DIR}"
    assert refs, f"no `uses: ./...` call collected under {WORKFLOW_DIR}"

    missing = [
        f"{workflow.relative_to(REPO_ROOT)}:{lineno} calls {target}"
        for workflow, lineno, target in refs
        if not (REPO_ROOT / target.removeprefix("./")).exists()
    ]
    assert missing == [], (
        "a called workflow does not exist, so GitHub will reject the calling "
        "workflow whole: " + "; ".join(missing)
    )
