"""Load all 17 thesauri into a SCRATCH in-memory dataset and query each, as a working session does.
Usage: workload.py <dataset> [--delete]. Never touches the `ots` dataset. Prints no credential."""

import asyncio
import json
import os
import sys
import time

REPO = os.environ.get(
    "OTS_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
)
# The imports below are deliberately after this point: FUSEKI_DATASET must be
# set before fuseki_client reads it at import, and REPO decides sys.path.
from dotenv import load_dotenv  # noqa: E402

load_dotenv(f"{REPO}/.env")
DATASET = sys.argv[1]
assert DATASET != "ots", "refusing to touch the ots dataset"
os.environ["FUSEKI_DATASET"] = DATASET
sys.path.insert(0, f"{REPO}/services/api")
import httpx  # noqa: E402
import fuseki_client as fc  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from kit import fuseki_mem_mib, AUTH  # noqa: E402


async def main():
    c = fc.FusekiClient()
    await c.ensure_dataset()
    out = {"dataset": DATASET, "loads": {}, "errors": []}
    t0 = time.monotonic()
    for fw in c.list_thesauri():
        t = time.monotonic()
        try:
            await c.ensure_thesaurus_loaded(fw)
            out["loads"][fw] = round(time.monotonic() - t, 2)
        except Exception as e:
            out["errors"].append(f"load {fw}: {type(e).__name__}: {str(e)[:120]}")
    out["load_all_s"] = round(time.monotonic() - t0, 1)
    t = time.monotonic()
    hits = 0
    for fw in c.list_thesauri():
        for term in ("order", "customer", "invoice"):
            try:
                hits += len(await c.search_thesaurus(fw, term))
            except Exception as e:
                out["errors"].append(f"search {fw}: {type(e).__name__}: {str(e)[:120]}")
    out["search_s"] = round(time.monotonic() - t, 1)
    out["search_hits"] = hits
    async with httpx.AsyncClient(auth=AUTH, timeout=300) as h:
        r = await h.post(
            f"{fc.FUSEKI_URL}/{DATASET}/query",
            data={"query": "SELECT (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s ?p ?o } }"},
            headers={"Accept": "application/sparql-results+json"},
        )
        out["triples"] = int(r.json()["results"]["bindings"][0]["n"]["value"])
    out["fuseki_mib_after"] = round(fuseki_mem_mib())
    if "--delete" in sys.argv:
        async with httpx.AsyncClient(auth=AUTH, timeout=120) as h:
            d = await h.delete(f"{fc.FUSEKI_URL}/$/datasets/{DATASET}")
            out["deleted"] = d.status_code
    print(json.dumps(out))


asyncio.run(main())
