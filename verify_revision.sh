#!/bin/bash
# Host-only checks. Separate project, credentials, network, image tag and volumes.
set -eu
cd "$(dirname "$0")"
mkdir -p data
exec > >(tee data/revision-host.log) 2>&1
unset APPLE_LLM LLM_URL LLM_KEY LLM_MODEL AI_LABELS EMBED_MODEL
failed=0
py=.localenv/bin/python
swiftc extract.swift -o .localenv/bin/extract && "$py" live_ai.py || failed=1
"$py" browser_test.py || failed=1
project="ledger-check-$(openssl rand -hex 6)"
export LEDGER_IMAGE="ledger-lens:$project"
export APP_TOKEN="$(openssl rand -hex 32)" DB_PASSWORD="$(openssl rand -hex 24)"
export APP_PORT="$("$py" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')"
export EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
echo "Isolated project $project using $EMBED_MODEL"
dc(){ docker compose --env-file /dev/null -p "$project" -f compose.yaml "$@"; }
dc config --quiet
dc build api
trap 'dc down --volumes' EXIT
dc up --no-build --wait --wait-timeout 240
dc ps
"$py" deployment_check.py
if ! "$py" verify_semantic.py; then
  dc logs --tail 25 api
  exit 1
fi
dc exec -T db psql -U ledger -d ledger -c 'SELECT model,count(*) FROM embeddings GROUP BY model'
echo "Docker verification passed"
exit "$failed"
