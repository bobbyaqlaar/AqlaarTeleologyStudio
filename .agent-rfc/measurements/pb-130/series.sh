#!/bin/bash
# Alternating series: recreate Fuseki at a heap, load thesauri into the scratch dataset, run the pressure probe.
set -u
D=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$D/../../.." && pwd); cd "$REPO"
PY="uv run --with-requirements services/api/requirements.txt -- python"
PING="$($PY -c "import sys; sys.path.insert(0,'$D'); from kit import FUSEKI_BASE; print(FUSEKI_BASE)")/\$/ping"
for X in default 1g 512m default 1g 512m; do
  if [ "$X" = default ]; then docker compose up -d --force-recreate fuseki >/dev/null 2>&1
  else printf 'services:\n  fuseki:\n    environment:\n      JVM_ARGS: "-Xmx%s"\n' "$X" > "$D/override.yml"; docker compose -f docker-compose.yml -f "$D/override.yml" up -d --force-recreate fuseki >/dev/null 2>&1; fi
  for i in $(seq 1 60); do curl -s -o /dev/null -w '%{http_code}' "$PING" | grep -q 200 && break; sleep 1; done
  $PY "$D/workload.py" pb130scratch >/dev/null 2>&1
  $PY "$D/pressure.py" "$X" 2>/dev/null | tail -1 >> "$D/series.jsonl"
done
docker compose up -d --force-recreate fuseki >/dev/null 2>&1
echo done
