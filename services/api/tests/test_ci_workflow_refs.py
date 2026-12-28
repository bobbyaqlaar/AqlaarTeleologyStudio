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

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"
WEB_CI = WORKFLOW_DIR / "ci-web.yml"
WEB_BASELINE = REPO_ROOT / "apps" / "web" / "ci-baseline.json"

# What `agentsmith`'s gate-step lister looks for
# (`~/.agent-framework/scripts/gate_steps.py:41`). A tag on a `uses:` step is an
# error there: the lister has no script to run for it.
GATE_TAG = "# agentsmith:gate"

# A step in a workflow's `steps:` list. `- name:`, `- uses:` and `- run:` all
# open one.
STEP_START = re.compile(r"^(\s*)-\s+(?:name|uses|run|id):")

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

    # The AgentSmith provider's actions exist only after the job checks the
    # provider out into `.agentsmith-provider` (excluded from git by the step
    # after it, never committed). That each one has its checkout, at the
    # declared release, earlier in the same job is
    # `test_every_agentsmith_pin_is_the_declared_release`'s assertion; everything
    # else must exist in this checkout. Both halves must have collected something.
    provider = f"./{PROVIDER_PATH}/"
    assert any(target.startswith(provider) for _, _, target in refs), (
        f"no `uses: {provider}...` collected — the exemption below matches nothing"
    )
    assert any(not target.startswith(provider) for _, _, target in refs), (
        "no repository-local `uses: ./...` collected besides the provider's"
    )
    missing = [
        f"{workflow.relative_to(REPO_ROOT)}:{lineno} calls {target}"
        for workflow, lineno, target in refs
        if not target.startswith(provider)
        and not (REPO_ROOT / target.removeprefix("./")).exists()
    ]
    assert missing == [], (
        "a called workflow does not exist, so GitHub will reject the calling "
        "workflow whole: " + "; ".join(missing)
    )


def step_block(lines: list[str], index: int) -> list[str]:
    """The `steps:` list item that encloses `lines[index]`.

    Bounded the way `gate_steps._item_bounds` bounds it: searching outward for
    the nearest key walks out of the step and finds the JOB's, which would
    attribute a tag to a step that does not exist.
    """
    start = index
    while start >= 0 and not STEP_START.match(lines[start]):
        start -= 1
    if start < 0:
        return []
    indent = len(STEP_START.match(lines[start]).group(1))
    end = start + 1
    while end < len(lines):
        line = lines[end]
        if line.strip():
            match = STEP_START.match(line)
            if match is not None and len(match.group(1)) <= indent:
                break
            if len(line) - len(
                line.lstrip()
            ) <= indent and not line.lstrip().startswith("#"):
                break
        end += 1
    return lines[start:end]


def test_web_ci_runs_the_unit_gate() -> None:
    assert WEB_CI.is_file(), f"the frontend gate is missing: {WEB_CI}"
    lines = WEB_CI.read_text(encoding="utf-8").splitlines()

    unit_steps = [
        block
        for index, line in enumerate(lines)
        if re.match(r"^\s*run:\s*npm test\s*$", line)
        for block in [step_block(lines, index)]
        if block
    ]
    assert unit_steps, "no step in ci-web.yml runs `npm test`"
    # The gate must be listable, or `run-the-gates-ci-lists` has nothing to read.
    assert any(any(GATE_TAG in line for line in block) for block in unit_steps), (
        f"the `npm test` step carries no {GATE_TAG!r} tag"
    )

    # A gate that keeps going after a failure is not a gate. Same property
    # test_governance_ci.py asserts of the API workflows.
    swallowed = [
        f"{number}: {line.strip()}"
        for number, line in enumerate(lines, start=1)
        if not line.lstrip().startswith("#")
        and ("continue-on-error" in line or "|| true" in line)
    ]
    assert swallowed == [], "ci-web.yml swallows a failure: " + "; ".join(swallowed)


def test_web_ci_builds_for_production() -> None:
    """PB-113: the app could not be built, and no job ran a build to say so."""
    lines = WEB_CI.read_text(encoding="utf-8").splitlines()
    build_steps = [
        step_block(lines, index)
        for index, line in enumerate(lines)
        if re.match(r"^\s*run:\s*npm run build\s*$", line)
    ]
    assert build_steps, "no step in ci-web.yml runs `npm run build`"
    assert any(any(GATE_TAG in line for line in block) for block in build_steps), (
        f"the `npm run build` step carries no {GATE_TAG!r} tag"
    )

    package = json.loads((WEB_BASELINE.parent / "package.json").read_text("utf-8"))
    assert package["scripts"]["build"] == "next build"
    # A build that skips the type check passes on the errors it exists to find.
    config = (WEB_BASELINE.parent / "next.config.ts").read_text(encoding="utf-8")
    assert "ignoreBuildErrors" not in config


def test_web_ci_baseline_is_readable() -> None:
    assert WEB_BASELINE.is_file(), f"the ratchet file is missing: {WEB_BASELINE}"
    baseline = json.loads(WEB_BASELINE.read_text(encoding="utf-8"))

    for key in ("tsc_errors", "eslint_errors"):
        assert key in baseline, f"{key} is missing from {WEB_BASELINE.name}"
        value = baseline[key]
        # `bool` is an `int`; a count that is `true` is not a count.
        assert isinstance(value, int) and not isinstance(value, bool), (
            f"{key} is {value!r}, not an integer — the ratchet cannot compare it"
        )
        assert value >= 0, f"{key} is negative: {value}"


def test_no_gate_step_is_tagged_on_a_uses_step() -> None:
    paths = sorted(set(WORKFLOW_DIR.glob("*.yml")) | set(WORKFLOW_DIR.glob("*.yaml")))
    assert paths, f"no workflow found under {WORKFLOW_DIR}"

    tagged = 0
    offenders: list[str] = []
    for workflow in paths:
        lines = workflow.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if line.strip() != GATE_TAG:
                continue
            tagged += 1
            block = step_block(lines, index)
            assert block, (
                f"{workflow.name}:{index + 1} carries {GATE_TAG!r} outside any step"
            )
            if any(re.match(r"^\s*-?\s*uses:", entry) for entry in block):
                offenders.append(f"{workflow.name}:{index + 1}")

    # `check-that-fires-on-everything`: with no tag anywhere this sweep would
    # report a clean result having looked at nothing.
    assert tagged, f"no {GATE_TAG!r} tag found under {WORKFLOW_DIR}"
    assert offenders == [], (
        f"{GATE_TAG!r} is on a `uses:` step, which the lister cannot run: "
        + "; ".join(offenders)
    )


# PB-135, moved to AgentSmith 4.1.3's form. One release, named in every workflow
# and in providers.json. GitHub alone can say whether that release exists (it
# did not once: `@v3.0.0` had no tag, so every Python, gate, eval and security
# job failed at "Set up job"); what this test can say is that a repin moved all
# of them, not some. From 4.1.3 AgentSmith's actions are not run by remote
# reference: each job checks the provider repository out at the release and
# runs `./.agentsmith-provider/.github/actions/<action>` from that checkout
# (AgentSmith `adopt.render_provider`), so the release is the checkout's `ref:`.
PROVIDER_REPO = "bobbyaqlaar/AgentSmithPvt"
PROVIDER_PATH = ".agentsmith-provider"
PROVIDER_TOKEN = "${{ secrets.AGENTSMITH_READ_TOKEN"
# Any `uses:` naming AgentSmith's repository, old public name or new, remotely.
# GitHub names ignore case.
REMOTE_AGENTSMITH = re.compile(
    r"""^\s*(?:-\s*)?uses:\s*['"]?bobbyaqlaar/agentsmith(?:pvt)?/""", re.IGNORECASE
)
PROVIDER_USE = re.compile(
    rf"""^\s*(?:-\s*)?uses:\s*['"]?\./{re.escape(PROVIDER_PATH)}/\.github/actions/[\w-]+"""
)
JOB_KEY = re.compile(r"^  ([\w-]+):\s*$")
PROVIDERS = REPO_ROOT / ".agenticframework" / "providers.json"


def workflow_jobs(lines: list[str]) -> list[tuple[str, list[str]]]:
    """(job id, its lines) for each job under `jobs:`."""
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith("jobs:"))
    except StopIteration:
        return []
    jobs: list[tuple[str, list[str]]] = []
    for index in range(start + 1, len(lines)):
        match = JOB_KEY.match(lines[index])
        if match is not None:
            jobs.append((match.group(1), []))
        elif jobs:
            jobs[-1][1].append(lines[index])
    return jobs


def step_value(block: list[str], key: str) -> str | None:
    for line in block:
        match = re.match(rf"""^\s*(?:-\s*)?{key}:\s*['"]?([^'"#]*?)['"]?\s*$""", line)
        if match is not None:
            return match.group(1).strip()
    return None


def test_every_agentsmith_pin_is_the_declared_release() -> None:
    declared = json.loads(PROVIDERS.read_text(encoding="utf-8"))["providers"]
    setup_repo, _, release = declared["gate"]["setup"].partition("@")
    major = re.match(r"v(\d+)\.\d+\.\d+$", release)
    assert major, f"providers.json gate.setup names no vX.Y.Z release: {release}"
    assert setup_repo == f"{PROVIDER_REPO}/.github/actions/setup-agentsmith", (
        f"providers.json gate.setup is not AgentSmith's step in {PROVIDER_REPO}: "
        f"{setup_repo}"
    )

    checkouts: list[str] = []
    uses = 0
    problems: list[str] = []
    for workflow in sorted(
        set(WORKFLOW_DIR.glob("*.yml")) | set(WORKFLOW_DIR.glob("*.yaml"))
    ):
        lines = workflow.read_text(encoding="utf-8").splitlines()
        problems += [
            f"{workflow.name}:{n}: remote AgentSmith `uses:` {line.strip()}"
            for n, line in enumerate(lines, start=1)
            if REMOTE_AGENTSMITH.match(line)
        ]
        for job, body in workflow_jobs(lines):
            where = f"{workflow.name} job {job}"
            ours = [i for i, line in enumerate(body) if PROVIDER_USE.match(line)]
            found = [
                i
                for i, line in enumerate(body)
                # GitHub names ignore case.
                if (step_value([line], "repository") or "").lower()
                == PROVIDER_REPO.lower()
            ]
            uses += len(ours)
            if not ours and not found:
                continue
            if len(found) != 1:
                problems.append(f"{where}: {len(found)} provider checkouts, not 1")
                continue
            block = step_block(body, found[0])
            checkouts.append(where)
            ref = step_value(block, "ref")
            if ref != release:
                problems.append(
                    f"{where}: provider checked out at {ref}, not {release}"
                )
            if step_value(block, "path") != PROVIDER_PATH:
                problems.append(
                    f"{where}: provider not checked out into {PROVIDER_PATH}"
                )
            if not any(PROVIDER_TOKEN in line for line in block):
                problems.append(
                    f"{where}: provider checkout reads no AGENTSMITH_READ_TOKEN"
                )
            if not ours:
                problems.append(f"{where}: checks the provider out and runs none of it")
            elif ours[0] < found[0]:
                problems.append(f"{where}: runs the provider before checking it out")
    assert problems == [], "; ".join(problems)
    # `check-that-fires-on-everything`: on 2026-12-29, one checkout in each of
    # eight workflows, and 16 provider actions run (setup-agentsmith in all
    # eight, four CD actions in the two CD workflows).
    assert len(checkouts) >= 8, f"only {len(checkouts)} provider checkouts: {checkouts}"
    assert uses >= 16, f"only {uses} AgentSmith actions run from the checkout"

    ranges = {
        port: spec.get("version")
        for port, spec in declared.items()
        if isinstance(spec, dict)
    }
    wrong = {port: rng for port, rng in ranges.items() if rng != f"^{major.group(1)}"}
    assert wrong == {}, f"version ranges that do not match {release}: {wrong}"


# PB-130. Fuseki's `ots` dataset is in-memory, so its heap holds the data. The
# image defaults to -Xmx4G — the whole Docker VM on an 8 GB host. Measured
# 2026-12-20 (.agent-rfc/measurements/pb-130/): all 17 thesauri fail at -Xmx192m
# (OutOfMemoryError), searches slow at 256m, and at 512m a model call stalled
# Fuseki ~19s twice in three runs. 1g bounds it with no measured cost.
COMPOSE = REPO_ROOT / "docker-compose.yml"
PYTHON_CI = WORKFLOW_DIR / "ci-python-fastapi.yml"
FUSEKI_HEAP_FLOOR_MIB = 256


def fuseki_jvm_args(text: str) -> str | None:
    """The `JVM_ARGS` value of the `fuseki:` service block, if it sets one."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip() != "fuseki:":
            continue
        indent = len(line) - len(line.lstrip())
        for inner in lines[index + 1 :]:
            if inner.strip() and len(inner) - len(inner.lstrip()) <= indent:
                break
            match = re.match(
                r"""^\s*JVM_ARGS:\s*['"]?([^'"#]+?)['"]?\s*(?:#.*)?$""", inner
            )
            if match:
                return match.group(1).strip()
    return None


def heap_mib(jvm_args: str) -> int:
    match = re.search(r"-Xmx(\d+)([gGmM])", jvm_args)
    assert match, f"no -Xmx in {jvm_args!r}"
    size, unit = int(match.group(1)), match.group(2).lower()
    return size * 1024 if unit == "g" else size


def test_fuseki_runs_the_same_bounded_heap_locally_and_in_ci() -> None:
    local = fuseki_jvm_args(COMPOSE.read_text(encoding="utf-8"))
    ci = fuseki_jvm_args(PYTHON_CI.read_text(encoding="utf-8"))
    assert local, (
        "docker-compose.yml sets no JVM_ARGS for fuseki: the image's -Xmx4G applies"
    )
    assert ci, "ci-python-fastapi.yml sets no JVM_ARGS for its fuseki service"
    assert local == ci, f"compose runs {local!r}, CI runs {ci!r}"
    assert heap_mib(local) >= FUSEKI_HEAP_FLOOR_MIB, (
        f"{local!r} is below the measured floor of {FUSEKI_HEAP_FLOOR_MIB}m"
    )


DEPLOYS = {
    "cd-production.yml": "DEPLOY_PRODUCTION_ENABLED",
    "cd-staging.yml": "DEPLOY_STAGING_ENABLED",
}


def test_a_deploy_runs_only_when_switched_on_and_never_without_a_command() -> None:
    """PB-153. Switched off, the job is skipped: every good push used to end in
    a red deploy that could not have worked. Switched on without a command, it
    still fails before the deploy step (PB-070): a run that deployed nothing
    must not be green."""
    for name, switch in DEPLOYS.items():
        text = (WORKFLOW_DIR / name).read_text(encoding="utf-8")
        head, _, steps = text.partition("    steps:\n")
        condition = re.search(r"^    if: >-\n((?:      .*\n)+)", head, re.MULTILINE)
        assert condition, f"{name}: the deploy job has no condition"
        terms = [term.strip() for term in condition.group(1).split("&&")]
        assert f"vars.{switch} == 'true'" in terms, (
            f"{name}: not behind {switch}: {terms}"
        )
        assert "github.event.workflow_run.conclusion == 'success'" in terms, name
        assert "||" not in condition.group(1), f"{name}: a second way in"

        guard = steps.find('- name: "Refuse an unwired')
        deploy = steps.find("id: deploy\n")
        assert 0 <= guard < deploy, (
            f"{name}: the refusal does not come before the deploy"
        )
        block = steps[guard : steps.index("      - name:", guard + 10)]
        assert 'if [ -z "${DEPLOY_COMMAND' in block and "exit 1" in block, name
        assert "continue-on-error" not in block, name


REQUIRE_CI = REPO_ROOT / ".github" / "scripts" / "require-ci-success.sh"


def test_a_deploy_asks_for_the_web_ci_of_the_commit_it_deploys() -> None:
    """PB-154. The deploys start on the Python CI alone, so they have to ask
    about the web CI, before anything is built or deployed."""
    for name in DEPLOYS:
        text = (WORKFLOW_DIR / name).read_text(encoding="utf-8")
        steps = text.partition("    steps:\n")[2]
        start = steps.find('- name: "Require the web CI')
        assert start >= 0, f"{name}: does not ask for the web CI"
        block = steps[start : steps.index("\n      - ", start)]
        assert "run: bash .github/scripts/require-ci-success.sh ci-web.yml" in block
        assert "SHA: ${{ github.event.workflow_run.head_sha }}" in block, name
        assert "BRANCH: ${{ github.event.workflow_run.head_branch }}" in block, name
        assert "continue-on-error" not in block and "if:" not in block, name
        assert start < steps.index("actions/gcp-auth"), f"{name}: asks after logging in"
        assert re.search(r"^      actions: read\b", text, re.MULTILINE), name
    # A filtered web CI would leave some commits with no run to ask about.
    web = WEB_CI.read_text(encoding="utf-8")
    assert re.search(r"^on: \[push, pull_request\]$", web, re.MULTILINE)


@pytest.mark.parametrize(
    ("answers", "code", "asked"),
    [
        (["completed success"], 0, 1),
        (["completed failure", "completed success"], 1, 1),
        (["completed cancelled", "completed success"], 1, 1),
        (["in_progress ", "completed success"], 0, 2),
        (["none", "completed success"], 0, 2),
        (["ERROR", "completed success"], 0, 2),
        (["ERROR", "completed failure"], 1, 2),
        (["in_progress "], 1, 3),
    ],
)
def test_only_a_successful_ci_run_lets_the_deploy_go_on(
    tmp_path: Path, answers: list[str], code: int, asked: int
) -> None:
    """Runs the real script against a `gh` that gives these answers in turn, and
    then the last one again. Three questions is all the time it is given."""
    (tmp_path / "answers").write_text("\n".join(answers) + "\n", encoding="utf-8")
    fake = tmp_path / "gh"
    fake.write_text(
        "#!/usr/bin/env bash\n"
        f'cd "{tmp_path}"\n'
        'echo "$*" >> calls\n'
        "n=$(wc -l < calls); total=$(wc -l < answers)\n"
        'line=$(sed -n "$((n < total ? n : total))p" answers)\n'
        '[ "$line" = ERROR ] && { echo "HTTP 502" >&2; exit 1; }\n'
        'echo "$line"\n',
        encoding="utf-8",
    )
    fake.chmod(0o755)
    result = subprocess.run(
        ["bash", str(REQUIRE_CI), "ci-web.yml"],
        env={
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "SHA": "abc123",
            "BRANCH": "main",
            "ATTEMPTS": "3",
            "PAUSE_SECONDS": "0",
        },
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == code, result.stdout + result.stderr
    calls = (tmp_path / "calls").read_text(encoding="utf-8").splitlines()
    assert len(calls) == asked, calls
    for wanted in ("--workflow ci-web.yml", "--commit abc123", "--branch main"):
        assert wanted in calls[0]
    assert "--event push" in calls[0]
    assert "ci-web.yml" in result.stdout and "abc123" in result.stdout
