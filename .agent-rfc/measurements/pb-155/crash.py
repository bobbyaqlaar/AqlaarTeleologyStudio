"""PB-155: SIGKILL Fuseki while concepts are being added, three times over.

Every add the client saw acknowledged must be there afterwards.
Usage: as measure.py, with the scratch container's name as the one argument.
"""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

CONTAINER = sys.argv[1]
URL = os.environ["FUSEKI_URL"]
assert ":3030" not in URL, "refusing to kill the real Fuseki"
os.environ["FUSEKI_DATASET"] = DATASET = "pb155-crash"
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services/api"))
import fuseki_client as fc  # noqa: E402
import httpx  # noqa: E402


async def main() -> None:
    c = fc.FusekiClient()
    g = c.graph_uri("crash", "o2c")
    acked: set[str] = set()
    async with httpx.AsyncClient(
        auth=(fc.FUSEKI_USER, fc.FUSEKI_PASSWORD), timeout=60
    ) as h:
        await h.delete(f"{URL}/$/datasets/{DATASET}")
        r = await h.post(
            f"{URL}/$/datasets", data={"dbName": DATASET, "dbType": "tdb2"}
        )
        r.raise_for_status()
        rounds = []
        for turn in range(3):
            loop = asyncio.get_running_loop()
            killer = loop.run_in_executor(
                None,
                lambda: subprocess.run(
                    ["sh", "-c", f"sleep 2; docker kill -s KILL {CONTAINER}"],
                    capture_output=True,
                    check=True,
                ),
            )
            n = 0
            try:
                while True:
                    uri = f"http://ots.local/ontology/C_{turn}_{n}"
                    await c.create_class(g, uri, f"C {turn} {n}", None, [g])
                    acked.add(uri)
                    n += 1
            except fc.FusekiError as error:
                # Expected: the kill. Printed, so another error does not pass for it.
                print(f"round {turn} ended: {error}", file=sys.stderr)
            await killer
            subprocess.run(
                ["docker", "start", CONTAINER], capture_output=True, check=True
            )
            while not await c.ping():
                await asyncio.sleep(0.5)
            stored = {x["uri"] for x in await c.fetch_graph(g)}
            rounds.append({"acknowledged": len(acked), "lost": len(acked - stored)})
        await h.delete(f"{URL}/$/datasets/{DATASET}")
    print(json.dumps({"kill_during_writes": rounds}))


asyncio.run(main())
