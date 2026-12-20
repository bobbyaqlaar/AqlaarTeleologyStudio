"""PB-130 pressure probe: a long local-model call while Fuseki and Postgres are probed directly once a second.
Usage: pressure.py <label>. Expects the pb130scratch dataset loaded. Prints no credential."""

import json
import os
import statistics
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
from kit import (
    FUSEKI_BASE,
    AUTH,
    pg,
    swapouts,
    swap_used_mb,
    fuseki_mem_mib,
    jvm_args,
    REPO,
)
import httpx

eps = json.load(open(f"{REPO}/apps/web/config/endpoints.json"))
OLLAMA = eps["services"]["ollama"]["url"].rstrip("/")
MODEL = os.environ.get("OTS_OLLAMA_MODEL", "qwen3:4b")
Q = """PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?c ?l WHERE { GRAPH ?g { ?c skos:prefLabel ?l FILTER(CONTAINS(LCASE(STR(?l)), "order")) } } LIMIT 25"""


def fq():
    t = time.monotonic()
    r = httpx.post(
        f"{FUSEKI_BASE}/pb130scratch/query",
        data={"query": Q},
        auth=AUTH,
        headers={"Accept": "application/sparql-results+json"},
        timeout=180,
    )
    r.raise_for_status()
    return time.monotonic() - t


def gen(n, prompt):
    return httpx.post(
        f"{OLLAMA}/api/generate",
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": n, "temperature": 0.7},
        },
        timeout=900,
    ).json()


label = sys.argv[1]
gen(5, "Say ok.")  # warm: the model resident, as in a working session
idle_f = [fq() for _ in range(5)]
idle_p = [pg() for _ in range(5)]
done = threading.Event()
res = {}
prompt = (
    ("You are a business-process analyst. " * 60)
    + "Write a detailed, numbered analysis of gaps in an order-to-cash process with 140 tasks, covering every task."
)


def run():
    t = time.monotonic()
    r = gen(1500, prompt)
    res["gen_s"] = round(time.monotonic() - t, 1)
    res["eval_count"] = r.get("eval_count")
    done.set()


s0, sw0 = swapouts(), swap_used_mb()
threading.Thread(target=run, daemon=True).start()
fl, pl = [], []
while not done.is_set():
    t = time.monotonic()
    try:
        fl.append(fq())
    except Exception:
        fl.append(180.0)
    try:
        pl.append(pg())
    except Exception:
        pl.append(60.0)
    time.sleep(max(0, 1 - (time.monotonic() - t)))
s1, sw1 = swapouts(), swap_used_mb()


def q(xs):
    return {
        "n": len(xs),
        "median": round(statistics.median(xs), 3),
        "p95": round(sorted(xs)[int(0.95 * (len(xs) - 1))], 3),
        "max": round(max(xs), 3),
    }


print(
    json.dumps(
        {
            "label": label,
            "jvm": jvm_args(),
            "fuseki_mib": round(fuseki_mem_mib()),
            **res,
            "idle_fuseki_max": round(max(idle_f), 3),
            "idle_pg_max": round(max(idle_p), 3),
            "fuseki": q(fl),
            "postgres": q(pl),
            "swapouts": s1 - s0,
            "swap_used_mb": [sw0, sw1],
        }
    )
)
