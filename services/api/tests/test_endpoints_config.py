"""PB-118 — endpoints are configured, not hardcoded, and the config is the only home."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from endpoints import endpoint, endpoint_from_env_or, port_of

API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = API_DIR.parents[1]

# Built at runtime so this file is not itself a match: a sweep that exempts
# itself has never been exercised.
_HOST = "local" + "host"
LITERAL = re.compile(rf"(?:{_HOST}|127\.0\.0\.1):\d{{2,5}}")

# Exemptions are per LINE, not per file: exempting a whole file would hide the
# next literal added anywhere in it. Each one is asserted below to STILL match on
# the line it names, so an exemption that has quietly become untrue fails this
# test instead of weakening it.
# The needle is the whole value, not just a name: a looser pattern would let a
# new literal hide on any line that merely mentions the variable.
EXEMPT = {
    # db.py and migrations/env.py were exempt here until PB-119 removed the URL
    # they carried. Their entries are gone rather than kept as decoration: this
    # test fails if an exemption stops being true, and that is how it was
    # noticed.
    "auth.py": (
        "OTS_OIDC_ISSUER (e.g. http://localhost:8081/realms/ots",
        "a docstring example naming the issuer; PB-118 moves values, not prose",
    ),
}


def _scrub(name: str, text: str) -> str:
    """The file without its exempted lines."""
    exempt = EXEMPT.get(name)
    if exempt is None:
        return text
    needle = exempt[0]
    return "\n".join(line for line in text.splitlines() if needle not in line)


def test_fuseki_url_comes_from_the_config_file() -> None:
    assert endpoint("services.fuseki.url") == "http://localhost:3030"
    assert endpoint("services.fuseki.dataset") == "ots-tdb2"


def test_a_missing_key_raises_and_names_it() -> None:
    with pytest.raises(RuntimeError, match=r"services\.fuseki\.nope"):
        endpoint("services.fuseki.nope")


def test_a_non_empty_environment_variable_wins_over_the_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from_file = endpoint("services.fuseki.url")
    monkeypatch.setenv("OTS_TEST_FUSEKI_URL", "http://fuseki.example.invalid:9999")
    assert (
        endpoint_from_env_or("OTS_TEST_FUSEKI_URL", "services.fuseki.url")
        == "http://fuseki.example.invalid:9999"
    )
    monkeypatch.setenv("OTS_TEST_FUSEKI_URL", "")
    assert (
        endpoint_from_env_or("OTS_TEST_FUSEKI_URL", "services.fuseki.url") == from_file
    )
    monkeypatch.delenv("OTS_TEST_FUSEKI_URL")
    assert (
        endpoint_from_env_or("OTS_TEST_FUSEKI_URL", "services.fuseki.url") == from_file
    )


def test_port_of_validates_what_it_returns() -> None:
    assert port_of("services.fuseki.url") == 3030
    assert port_of("profiles.e2eAuthRequired.api") == 8002
    with pytest.raises(RuntimeError, match="port"):
        port_of("services.fuseki.dataset")


def test_compose_publishes_the_ports_the_config_file_names() -> None:
    """The one unremovable duplicate, pinned by parsing the other side."""
    compose = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text())
    published = {
        name: [str(entry).split(":")[0] for entry in (service.get("ports") or [])]
        for name, service in compose["services"].items()
    }
    assert published["fuseki"] == [str(port_of("services.fuseki.url"))]
    assert published["keycloak"] == [str(port_of("services.keycloak.issuer"))]
    # PB-155: `ots` is the old in-memory dataset; compose must not bring it back.
    assert compose["services"]["api"]["environment"]["FUSEKI_DATASET"] == endpoint(
        "services.fuseki.dataset"
    )


def test_no_api_source_file_hardcodes_a_host_and_port() -> None:
    files = [p for p in API_DIR.rglob("*.py") if "tests" not in p.parts]
    assert len(files) > 30, (
        f"the sweep walked {len(files)} files under services/api — too few to have covered it"
    )
    assert LITERAL.search(f"url = 'http://{_HOST}:1234'"), (
        "the sweep cannot catch a violation"
    )

    offenders = sorted(
        str(p.relative_to(API_DIR))
        for p in files
        if LITERAL.search(_scrub(str(p.relative_to(API_DIR)), p.read_text()))
    )
    assert offenders == [], (
        "hardcoded host:port in services/api — put it in apps/web/config/endpoints.json and read it "
        f"through endpoints.py (PB-118). Exempt lines only: {EXEMPT}"
    )


@pytest.mark.parametrize("name", sorted(EXEMPT))
def test_each_exemption_still_has_something_to_exempt(name: str) -> None:
    needle, why = EXEMPT[name]
    exempted = [
        line
        for line in (API_DIR / name).read_text().splitlines()
        if needle in line and LITERAL.search(line)
    ]
    assert exempted, (
        f"{name} no longer hardcodes a host and port on a {needle!r} line — "
        f"delete its EXEMPT entry ({why})"
    )
