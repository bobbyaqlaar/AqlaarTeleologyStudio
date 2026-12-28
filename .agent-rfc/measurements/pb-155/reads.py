"""PB-155: the two whole-store reads, old and new query alternating in one run.

Comparing two separate runs misled: untouched operations differed by 4 to 6
times. Usage: as measure.py, without arguments. 2,500 data models, all thesauri.
"""

import asyncio
import json
import os
import statistics
import sys
import time
from pathlib import Path

URL = os.environ["FUSEKI_URL"]
assert ":3030" not in URL, "refusing to measure on the real Fuseki"
REPO = Path(__file__).resolve().parents[3]
os.environ["FUSEKI_DATASET"] = DATASET = "pb155-reads"
sys.path.insert(0, str(REPO / "services/api"))
import fuseki_client as fc  # noqa: E402
import httpx  # noqa: E402

OLD_LIST = "SELECT DISTINCT ?g WHERE { GRAPH ?g { ?s ?p ?o } }"
OLD_ANCESTORS = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?c ?super WHERE {
  VALUES ?c { %s }
  GRAPH ?g { ?c (rdfs:subClassOf|skos:broader)+ ?super }
}"""


async def main() -> None:
    c = fc.FusekiClient()
    ttl = c.baseline_path("o2c", "telecom").read_text()
    async with httpx.AsyncClient(
        auth=(fc.FUSEKI_USER, fc.FUSEKI_PASSWORD), timeout=300
    ) as h:
        await h.delete(f"{URL}/$/datasets/{DATASET}")
        await c.ensure_dataset()
        for name in c.list_thesauri():
            await c.ensure_thesaurus_loaded(name)
        await c._put_ttl(c.graph_uri("e0", "o2c"), ttl, "template")
        for first in range(1, 2500, 250):
            copies = " ; ".join(
                f"COPY <{c.graph_uri('e0', 'o2c')}> TO <{c.graph_uri(f'e{n}', 'o2c')}>"
                for n in range(first, min(first + 250, 2500))
            )
            r = await h.post(f"{URL}/{DATASET}/update", data={"update": copies})
            r.raise_for_status()
        uris = [x["uri"] for x in await c.fetch_graph(c.graph_uri("e1", "o2c"))][:10]
        old_ancestors = OLD_ANCESTORS % " ".join(f"<{u}>" for u in uris)
        reads = {
            "list_old": lambda: c.query(OLD_LIST),
            "list_new": c.list_graph_uris,
            "ancestors_old": lambda: c.query(old_ancestors),
            "ancestors_new": lambda: c.ancestor_map("e1", uris),
        }
        took: dict[str, list[float]] = {name: [] for name in reads}
        for _ in range(7):
            for name, read in reads.items():
                start = time.monotonic()
                await read()
                took[name].append(time.monotonic() - start)
        out = {
            name: {
                "median": round(statistics.median(t), 3),
                "min": round(min(t), 3),
                "max": round(max(t), 3),
            }
            for name, t in took.items()
        }
        out["graphs"] = len(await c.list_graph_uris())
        await h.delete(f"{URL}/$/datasets/{DATASET}")
    print(json.dumps({"alternating_reads": out}))


asyncio.run(main())
