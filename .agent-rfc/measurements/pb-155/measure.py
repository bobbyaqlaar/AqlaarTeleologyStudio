"""PB-155: one storage type, measured on a SCRATCH Fuseki. Never the real one.

Usage: FUSEKI_URL=http://localhost:3031 FUSEKI_USER=.. FUSEKI_PASSWORD=.. \
         measure.py <mem|tdb2> <engagement graphs> <container>
Creates and deletes the dataset `pb155-<type>`. Prints one JSON line.
"""

import asyncio
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

KIND, COUNT, CONTAINER = sys.argv[1], int(sys.argv[2]), sys.argv[3]
URL = os.environ["FUSEKI_URL"]
assert ":3030" not in URL, "refusing to measure on the real Fuseki"
REPO = Path(__file__).resolve().parents[3]
os.environ["FUSEKI_DATASET"] = DATASET = f"pb155-{KIND}"
os.environ["OTS_BASELINE_DIR"] = str(REPO / "data/baselines")
os.environ["OTS_THESAURUS_DIR"] = str(REPO / "data/thesaurus")
sys.path.insert(0, str(REPO / "services/api"))
import fuseki_client as fc  # noqa: E402
import httpx  # noqa: E402

AUTH = (fc.FUSEKI_USER, fc.FUSEKI_PASSWORD)
out: dict = {"type": KIND, "engagement_graphs": COUNT, "errors": []}


def mib() -> str:
    line = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", CONTAINER],
        capture_output=True,
        text=True,
    ).stdout
    return line.split("/")[0].strip()


async def timed(name, make, repeat=1):
    took = []
    for i in range(repeat):
        start = time.monotonic()
        try:
            await make(i)
        except Exception as error:  # noqa: BLE001 - recorded, not hidden
            out["errors"].append(f"{name}: {type(error).__name__}: {str(error)[:140]}")
            return
        took.append(time.monotonic() - start)
    out[name] = round(statistics.median(took), 3)
    if repeat > 1:
        out[name + "_max"] = round(max(took), 3)


async def main() -> None:
    c = fc.FusekiClient()
    async with httpx.AsyncClient(auth=AUTH, timeout=600) as h:
        await h.delete(f"{URL}/$/datasets/{DATASET}")
        made = await h.post(
            f"{URL}/$/datasets", data={"dbName": DATASET, "dbType": KIND}
        )
        made.raise_for_status()

        async def thesauri(_):
            for name in c.list_thesauri():
                await c.ensure_thesaurus_loaded(name)

        await timed("load_17_thesauri", thesauri)
        out["mem_after_thesauri"] = mib()

        # One real template graph, copied COUNT times as N-Quads.
        await c.load_baseline(c.graph_uri("e0", "o2c"), "o2c", "telecom")
        got = await h.get(
            f"{URL}/{DATASET}/data",
            params={"graph": c.graph_uri("e0", "o2c")},
            headers={"Accept": "application/n-triples"},
        )
        rows = [r[:-1].rstrip() for r in got.text.splitlines() if r.endswith(".")]
        out["triples_per_graph"] = len(rows)

        async def bulk(_):
            for first in range(1, COUNT, 100):
                body = "\n".join(
                    f"{r} <{c.graph_uri(f'e{n}', 'o2c')}> ."
                    for n in range(first, min(first + 100, COUNT))
                    for r in rows
                )
                r = await h.post(
                    f"{URL}/{DATASET}/data",
                    content=body,
                    headers={"Content-Type": "application/n-quads"},
                )
                r.raise_for_status()

        await timed("load_engagement_graphs", bulk)
        g = c.graph_uri("e1", "o2c")
        ns = "http://ots.local/ontology/"
        await timed(
            "search_thesaurus",
            lambda i: c.search_thesaurus(
                ("apqc", "etom", "sid")[i % 3], ("order", "invoice")[i % 2]
            ),
            9,
        )
        await timed("read_ontology", lambda _: c.fetch_ontology(g), 7)
        await timed(
            "add_concept",
            lambda i: c.create_class(g, f"{ns}Concept_{i}", f"Added {i}", None, [g]),
            7,
        )
        await timed("list_graph_uris", lambda _: c.list_graph_uris(), 3)
        classes = await c.fetch_graph(g)
        uris = [x["uri"] for x in classes][:10]
        await timed("ancestor_map", lambda _: c.ancestor_map("e1", uris), 3)
        await timed(
            "clear_graph", lambda i: c.clear_graph(c.graph_uri(f"e{i + 2}", "o2c")), 3
        )
        await timed(
            "load_template",
            lambda i: c.load_baseline(
                c.graph_uri(f"e{i + 2}", "o2c"), "o2c", "telecom"
            ),
            3,
        )
        out["mem_after_work"] = mib()
        out["disk"] = subprocess.run(
            ["docker", "exec", CONTAINER, "sh", "-c", "du -sh /fuseki/databases"],
            capture_output=True,
            text=True,
        ).stdout.split("\t")[0]
        before = await c.graph_triple_count(g)
        for how in (["restart"], ["kill", "-s", "KILL"]):
            subprocess.run(["docker", *how, CONTAINER], capture_output=True, check=True)
            if how[0] == "kill":
                subprocess.run(["docker", "start", CONTAINER], capture_output=True)
            start = time.monotonic()
            while not await c.ping():
                await asyncio.sleep(0.5)
                assert time.monotonic() - start < 90, "Fuseki did not come back"
            out[f"back_after_{how[0]}"] = round(time.monotonic() - start, 1)
            after = await c.graph_triple_count(g)
            out[f"kept_after_{how[0]}"] = f"{after} of {before}"
        out["deleted"] = (await h.delete(f"{URL}/$/datasets/{DATASET}")).status_code
    print(json.dumps(out))


asyncio.run(main())
