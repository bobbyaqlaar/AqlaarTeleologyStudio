"""PB-119 — credentials come from the environment, never from code or config."""

from __future__ import annotations

import importlib
import re
import subprocess
from pathlib import Path

import pytest
import yaml
from credentials import database_url, required

API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = API_DIR.parents[1]

# A URL carrying its own credentials: scheme://user:password@host
URL_WITH_CREDENTIALS = re.compile(r"://[A-Za-z0-9_.\-]+:[A-Za-z0-9_.\-]+@")

# Still carrying credentials, on purpose, each with the condition that unblocks
# it. Asserted below to STILL match, so an entry that has become untrue fails
# this test instead of quietly widening it.
EXEMPT = {
    ".github/workflows/ci-python-fastapi.yml": (
        "throwaway CI service containers; the fix needs repository secrets the owner "
        "must create first, and an unset secret expands to an empty string — PB-121"
    ),
}
# Records are history and prose, not configuration a process reads.
EXEMPT_TREES = (".agent-rfc/",)


def tracked_text(paths: list[str]) -> dict[str, str]:
    """Each path as git tracks it — the index — not as it sits on this disk.

    PB-138. Read from disk, the sweep judged a developer's uncommitted edit as
    repository state, and a clean checkout (CI) disagreed. In CI the index is
    the checked-out commit; locally it is what the next commit will contain.
    """
    batch = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=REPO_ROOT,
        input="".join(f":{path}\n" for path in paths).encode(),
        capture_output=True,
        check=True,
    ).stdout
    texts: dict[str, str] = {}
    offset = 0
    for path in paths:
        header_end = batch.index(b"\n", offset)
        header = batch[offset:header_end].split()
        assert header[-1] != b"missing", f"{path} is not in the index"
        size = int(header[2])
        body = batch[header_end + 1 : header_end + 1 + size]
        texts[path] = body.decode(errors="ignore")
        offset = header_end + 1 + size + 1
    return texts


def test_required_raises_on_unset_and_on_blank(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OTS_TEST_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="OTS_TEST_SECRET"):
        required("OTS_TEST_SECRET")
    monkeypatch.setenv("OTS_TEST_SECRET", "")
    with pytest.raises(RuntimeError, match="OTS_TEST_SECRET"):
        required("OTS_TEST_SECRET")
    monkeypatch.setenv("OTS_TEST_SECRET", "   ")
    with pytest.raises(RuntimeError, match="OTS_TEST_SECRET"):
        required("OTS_TEST_SECRET")
    monkeypatch.setenv("OTS_TEST_SECRET", "a-value")
    assert required("OTS_TEST_SECRET") == "a-value"


def test_required_points_at_the_template_rather_than_a_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTS_TEST_SECRET", raising=False)
    with pytest.raises(RuntimeError, match=r"\.env\.example"):
        required("OTS_TEST_SECRET")


def test_database_url_prefers_the_variable_then_composes_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OTS_DATABASE_URL", "postgresql+psycopg://set:by@host:1/db")
    assert database_url() == "postgresql+psycopg://set:by@host:1/db"

    monkeypatch.delenv("OTS_DATABASE_URL")
    monkeypatch.delenv("OTS_DB_NAME", raising=False)
    monkeypatch.setenv("OTS_DB_USER", "someone")
    monkeypatch.setenv("OTS_DB_PASSWORD", "a-password")
    composed = database_url()
    assert composed == "postgresql+psycopg://someone:a-password@localhost:5434/ots"

    # PB-163: the browser suite names its own database without a credential.
    monkeypatch.setenv("OTS_DB_NAME", "another")
    assert database_url() == composed.removesuffix("/ots") + "/another"
    # Blank is how playwright.config.ts sets a variable the shell may hold aside.
    monkeypatch.setenv("OTS_DATABASE_URL", "")
    assert database_url() == composed.removesuffix("/ots") + "/another"


def test_database_url_raises_rather_than_guessing_a_credential(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTS_DATABASE_URL", raising=False)
    monkeypatch.setenv("OTS_DB_USER", "someone")
    monkeypatch.delenv("OTS_DB_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="OTS_DB_PASSWORD"):
        database_url()


def test_fuseki_client_has_no_baked_in_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reloaded with the variable gone, the module refuses to import."""
    import fuseki_client

    monkeypatch.delenv("FUSEKI_PASSWORD", raising=False)
    # Put back object for object: a second reload would make a new FusekiError,
    # which the routers that hold the old one no longer catch.
    before = dict(vars(fuseki_client))
    try:
        with pytest.raises(RuntimeError, match="FUSEKI_PASSWORD"):
            importlib.reload(fuseki_client)
    finally:
        vars(fuseki_client).update(before)
    assert fuseki_client.FUSEKI_PASSWORD


def test_the_image_declares_no_credential() -> None:
    dockerfile = (API_DIR / "Dockerfile").read_text()
    offenders = [
        line
        for line in dockerfile.splitlines()
        if re.match(r"\s*ENV\s+\S*(USER|PASSWORD|SECRET|TOKEN|KEY)\S*\s*=", line)
    ]
    assert offenders == [], f"credentials baked into the image: {offenders}"


def test_every_compose_credential_comes_from_the_environment() -> None:
    compose = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text())
    checked = 0
    literals = {}
    for name, service in compose["services"].items():
        for key, value in (service.get("environment") or {}).items():
            value = str(value)
            # A credential's own key must be an interpolation, whole.
            if re.search(r"(PASSWORD|SECRET|TOKEN|_USER)$", key):
                checked += 1
                if not value.startswith("${"):
                    literals[f"{name}.{key}"] = value
            # Any value may carry one inside a URL, which is the other way in.
            if URL_WITH_CREDENTIALS.search(value):
                literals[f"{name}.{key}"] = value
    assert checked >= 5, f"the check looked at {checked} credential keys — too few"
    assert literals == {}, f"compose carries literal credentials: {literals}"


def test_no_tracked_file_embeds_credentials_in_a_url() -> None:
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert len(tracked) > 300, (
        f"git ls-files returned {len(tracked)} paths — sweep is blind"
    )
    assert URL_WITH_CREDENTIALS.search("postgresql://u:p@h/db"), (
        "the sweep cannot match"
    )

    scanned = [
        path
        for path in tracked
        if not path.startswith(EXEMPT_TREES)
        and not path.endswith((".lock", "package-lock.json", ".md"))
        and "/tests/" not in path
        and not path.endswith((".test.ts", ".test.tsx"))
    ]
    assert len(scanned) > 200, f"the sweep scanned {len(scanned)} files — too few"

    offenders = sorted(
        path
        for path, text in tracked_text(scanned).items()
        if URL_WITH_CREDENTIALS.search(text)
    )
    assert offenders == sorted(EXEMPT), (
        "credentials embedded in a URL — read them from the environment through "
        "credentials.required (PB-119). Scope: tracked files a process reads — "
        "Markdown is prose and test files hold fixtures, so both are out, and "
        f"postgres_url.py is checked by name below. Exempt, with reasons: {EXEMPT}"
    )


def test_the_test_database_helper_carries_no_credential() -> None:
    """The one file under tests/ that is configuration rather than a fixture.

    Four suites create databases through it, and it used to carry an admin
    credential as its local default.
    """
    source = (API_DIR / "tests" / "postgres_url.py").read_text()
    assert not URL_WITH_CREDENTIALS.search(source), (
        "services/api/tests/postgres_url.py embeds credentials in a URL — compose it "
        "from endpoints.json plus OTS_DB_USER and OTS_DB_PASSWORD (PB-119)"
    )
    assert "required(" in source, (
        "it should read its credentials through credentials.required"
    )


@pytest.mark.parametrize("path", sorted(EXEMPT))
def test_each_exemption_still_has_something_to_exempt(path: str) -> None:
    assert URL_WITH_CREDENTIALS.search(tracked_text([path])[path]), (
        f"{path} no longer embeds credentials in a URL — delete its EXEMPT entry "
        f"({EXEMPT[path]})"
    )


def test_the_keycloak_realm_is_a_declared_gap_not_a_silent_one() -> None:
    """PB-121. The realm ships plaintext demo users; this states it out loud."""
    import json

    realm = json.loads((REPO_ROOT / "infra/keycloak/ots-realm.json").read_text())
    with_passwords = sorted(
        user["username"]
        for user in realm.get("users", [])
        if any(
            c.get("type") == "password" and c.get("value")
            for c in user.get("credentials", [])
        )
    )
    assert with_passwords == ["alex", "jordan"], (
        "infra/keycloak/ots-realm.json's demo users changed. PB-119 left them: Keycloak's "
        "realm import does not interpolate environment variables, and :8081 is held by an "
        "unrelated process here, so no replacement path could be run. PB-121 owns it — "
        "update that row and this assertion together"
    )
