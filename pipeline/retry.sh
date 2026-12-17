#!/usr/bin/env bash
# retry.sh STEP_NAME CMD... : run CMD, retry twice with a wait (manual 10.2). Never used for publishing.
# Records the step in work/$ITEM/.last_step so mark_failed.py can say where a render stopped.
set -uo pipefail
step="$1"; shift
if [ -n "${ITEM:-}" ]; then
  mkdir -p "${WORK_DIR:-work}/$ITEM" && echo "$step" > "${WORK_DIR:-work}/$ITEM/.last_step"
fi
for attempt in 1 2 3; do
  "$@"; rc=$?
  [ "$rc" -eq 0 ] && exit 0
  # exit 3 = paused on purpose (images.py time limit): retrying would only hit the same limit
  if [ "$rc" -eq 3 ]; then echo "step=$step paused (work so far is saved)"; exit 3; fi
  # exit 4 = the owner's recording needs a new take (owner_voice.py): retrying gives the same answer
  if [ "$rc" -eq 4 ]; then echo "step=$step needs a new recording from the owner"; exit 4; fi
  echo "step=$step attempt=$attempt failed"
  [ "$attempt" -lt 3 ] && sleep $((attempt * 60))
done
echo "step=$step FAILED after 3 attempts"
exit 1
