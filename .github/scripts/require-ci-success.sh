#!/usr/bin/env bash
# Succeeds only when the newest push run of a CI workflow, for the commit about
# to be deployed, has succeeded (PB-154). Anything else refuses the deploy:
# failed, cancelled, never listed, or not finished in time.
#
#   SHA=<commit> BRANCH=<branch> require-ci-success.sh <workflow file>
#
# Needs `gh`, GH_TOKEN and GH_REPO, and the job permission `actions: read`.
set -euo pipefail

workflow="$1"
attempts="${ATTEMPTS:-60}"       # 60 questions, 15 seconds apart: 15 minutes
pause="${PAUSE_SECONDS:-15}"

for ((i = 1; i <= attempts; i++)); do
  # GitHub not answering is not an answer about the CI, so it is asked again.
  state=$(gh run list --workflow "$workflow" --commit "$SHA" --branch "$BRANCH" \
    --event push --limit 1 --json status,conclusion \
    --jq 'if length == 0 then "none" else "\(.[0].status) \(.[0].conclusion)" end') ||
    state="unknown"
  case "$state" in
    "completed success")
      echo "$workflow succeeded for $SHA."
      exit 0
      ;;
    completed*)
      echo "$workflow for $SHA: $state. Not deployed."
      exit 1
      ;;
  esac
  echo "$workflow for $SHA: $state. Asking again ($i of $attempts)."
  if ((i < attempts)); then
    sleep "$pause"
  fi
done

echo "$workflow did not succeed for $SHA in time. Not deployed."
exit 1
