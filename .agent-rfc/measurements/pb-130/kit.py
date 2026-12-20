"""PB-130 measurement kit. Reads credentials from the repo's .env; prints none."""

import json
import os
import subprocess
import sys
import time
import httpx
import psycopg
from dotenv import dotenv_values

REPO = os.environ.get(
    "OTS_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
)
ENV = dotenv_values(f"{REPO}/.env")
# Endpoints from the repo's one home for them (PB-118), never a literal.
_SERVICES = json.load(open(f"{REPO}/apps/web/config/endpoints.json"))["services"]
FUSEKI_BASE = _SERVICES["fuseki"]["url"].rstrip("/")
FUSEKI = f"{FUSEKI_BASE}/{_SERVICES['fuseki']['dataset']}/query"
AUTH = (ENV["FUSEKI_USER"], ENV["FUSEKI_PASSWORD"])
_PG = _SERVICES["postgres"]
PG = (
    f"host={_PG['host']} port={_PG['port']} dbname={_PG['database']} "
    f"user={ENV['OTS_DB_USER']} password={ENV['OTS_DB_PASSWORD']}"
)


def fuseki(q, timeout=120):
    t = time.monotonic()
    r = httpx.post(
        FUSEKI,
        data={"query": q},
        auth=AUTH,
        headers={"Accept": "application/sparql-results+json"},
        timeout=timeout,
    )
    r.raise_for_status()
    return time.monotonic() - t, r.json()


def pg():
    t = time.monotonic()
    with psycopg.connect(PG, connect_timeout=60) as c:
        c.execute("SELECT count(*) FROM engagements").fetchone()
    return time.monotonic() - t


def fuseki_mem_mib():
    out = (
        subprocess.run(
            [
                "docker",
                "stats",
                "--no-stream",
                "--format",
                "{{.MemUsage}}",
                "ots-fuseki-1",
            ],
            capture_output=True,
            text=True,
        )
        .stdout.split("/")[0]
        .strip()
    )
    n = float(out[:-3])
    unit = out[-3:]
    return n * {"MiB": 1, "GiB": 1024, "KiB": 1 / 1024}[unit]


def swapouts():
    for line in subprocess.run(
        ["vm_stat"], capture_output=True, text=True
    ).stdout.splitlines():
        if line.startswith("Swapouts"):
            return int(line.split(":")[1].strip().rstrip("."))


def swap_used_mb():
    s = subprocess.run(
        ["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True
    ).stdout
    return float(s.split("used = ")[1].split("M")[0])


def jvm_args():
    script = 'for p in /proc/[0-9]*; do c=$(tr "\\0" " " < $p/cmdline 2>/dev/null); case "$c" in *FusekiCmd*) echo "$c";; esac; done'
    out = subprocess.run(
        ["docker", "exec", "ots-fuseki-1", "sh", "-c", script],
        capture_output=True,
        text=True,
    ).stdout
    line = next((row for row in out.splitlines() if "java" in row), "")
    return " ".join(a for a in line.split() if a.startswith("-X"))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "state":
        dt, j = fuseki(
            "SELECT (COUNT(DISTINCT ?g) AS ?graphs) (COUNT(*) AS ?triples) WHERE { GRAPH ?g { ?s ?p ?o } }"
        )
        b = j["results"]["bindings"][0]
        print(
            json.dumps(
                {
                    "jvm": jvm_args(),
                    "fuseki_mib": round(fuseki_mem_mib()),
                    "graphs": b["graphs"]["value"],
                    "triples": b["triples"]["value"],
                    "count_query_s": round(dt, 2),
                    "pg_s": round(pg(), 3),
                    "swap_used_mb": swap_used_mb(),
                }
            )
        )
