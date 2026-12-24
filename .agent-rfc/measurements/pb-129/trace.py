"""Every API call in a set of Playwright traces: the AI steps, and the slowest.

    npx playwright test --workers=1 --trace on --output=<dir> e2e/demo-script.spec.ts
    python3 .agent-rfc/measurements/pb-129/trace.py <dir>

Reads the browser's own network records, so a time includes the wait for the
API, not only the API's work. readings.jsonl holds the three PB-129 runs.
"""

import json
import sys
import zipfile
from pathlib import Path

AI_STEPS = ("draft-", "bridge-gaps", "analyze")


def calls(trace: Path) -> list[tuple[float, str, int, str]]:
    """(seconds, method, status, route) for each /api/v1 call."""
    found = []
    with zipfile.ZipFile(trace) as archive:
        for name in archive.namelist():
            if not name.endswith(".network"):
                continue
            for line in archive.read(name).decode().splitlines():
                shot = json.loads(line)["snapshot"]
                method = shot["request"]["method"]
                _, _, route = shot["request"]["url"].partition("/api/v1/")
                if route and method != "OPTIONS":
                    seconds = shot["time"] / 1000
                    status = shot["response"]["status"]
                    found.append((seconds, method, status, route))
    return found


for path in sorted(Path(sys.argv[1]).rglob("trace.zip")):
    seen = calls(path)
    failed = [call[1:] for call in seen if call[2] >= 400 or call[2] < 1]
    print(f"== {path.parent.name}: {len(seen)} calls; failed: {failed}")
    ai = [call for call in seen if any(step in call[3] for step in AI_STEPS)]
    for title, group in (("AI steps", ai), ("slowest", sorted(seen)[-6:])):
        print(f" {title}:")
        for seconds, method, status, route in group:
            print(f"  {seconds:7.2f}s {method} {status} {route}")
