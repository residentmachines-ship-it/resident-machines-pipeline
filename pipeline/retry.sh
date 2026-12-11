#!/usr/bin/env bash
# retry.sh STEP_NAME CMD... : run CMD, retry twice with a wait (manual 10.2). Never used for publishing.
# Records the step in work/$ITEM/.last_step so mark_failed.py can say where a render stopped.
set -uo pipefail
step="$1"; shift
if [ -n "${ITEM:-}" ]; then
  mkdir -p "${WORK_DIR:-work}/$ITEM" && echo "$step" > "${WORK_DIR:-work}/$ITEM/.last_step"
fi
for attempt in 1 2 3; do
  "$@" && exit 0
  echo "step=$step attempt=$attempt failed"
  [ "$attempt" -lt 3 ] && sleep $((attempt * 60))
done
echo "step=$step FAILED after 3 attempts"
exit 1
