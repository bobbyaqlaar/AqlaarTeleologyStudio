#!/bin/bash
# usage: run_config.sh <xmx or default>
set -u
D=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$D/../../.." && pwd); X=$1
cd "$REPO"
PY="uv run --with-requirements services/api/requirements.txt -- python"
PING="$($PY -c "import sys; sys.path.insert(0,'$D'); from kit import FUSEKI_BASE; print(FUSEKI_BASE)")/\$/ping"
if [ "$X" = default ]; then
  docker compose up -d --force-recreate fuseki >/dev/null 2>&1
else
  printf 'services:\n  fuseki:\n    environment:\n      JVM_ARGS: "-Xmx%s"\n' "$X" > "$D/override.yml"
  docker compose -f docker-compose.yml -f "$D/override.yml" up -d --force-recreate fuseki >/dev/null 2>&1
fi
for i in $(seq 1 60); do curl -s -o /dev/null -w '%{http_code}' "$PING" | grep -q 200 && break; sleep 1; done
rm -f "$D/stop" "$D/peak"
( peak=0; while [ ! -f "$D/stop" ]; do m=$($PY -c "import sys; sys.path.insert(0,'$D'); from kit import fuseki_mem_mib; print(round(fuseki_mem_mib()))" 2>/dev/null); [ -n "$m" ] && [ "$m" -gt "$peak" ] && peak=$m && echo $peak > "$D/peak"; sleep 2; done ) >/dev/null 2>&1 &
$PY "$D/workload.py" pb130scratch --delete > "$D/out_$X.json" 2>"$D/err_$X.log"; rc=$?
touch "$D/stop"; wait
echo "{\"xmx\":\"$X\",\"rc\":$rc,\"jvm\":\"$($PY -c "import sys; sys.path.insert(0,'$D'); from kit import jvm_args; print(jvm_args())" 2>/dev/null)\",\"peak_mib\":$(cat "$D/peak" 2>/dev/null || echo null),\"result\":$(cat "$D/out_$X.json" 2>/dev/null || echo null)}"
