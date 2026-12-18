#!/bin/bash
set -u
cd "$(dirname "$0")" || exit 1
mkdir -p data
failed=0
run_check(){
  local name="$1"
  shift
  "$@" >"data/$name.log" 2>&1
  local status=$?
  echo "$name exit code $status"
  tail -5 "data/$name.log"
  if [ "$status" -ne 0 ]; then failed=1; fi
}
run_check browser .localenv/bin/python browser_test.py
run_check generation .localenv/bin/python live_ai.py
run_check engine docker info --format '{{.ServerVersion}}'
exit "$failed"
