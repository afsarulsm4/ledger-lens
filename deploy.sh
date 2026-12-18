#!/bin/bash
set -eu
cd "$(dirname "$0")"
docker info --format '{{.ServerVersion}}'
docker compose version
mkdir -p data
umask 077
if [ ! -f data/deployment.env ]; then
  printf 'APP_TOKEN=%s\nDB_PASSWORD=%s\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 24)" > data/deployment.env
fi
export APP_TOKEN="${APP_TOKEN:-$(sed -n 's/^APP_TOKEN=//p' data/deployment.env)}"
export DB_PASSWORD="${DB_PASSWORD:-$(sed -n 's/^DB_PASSWORD=//p' data/deployment.env)}"
docker compose config --quiet
docker compose up --build --wait --wait-timeout 180
.localenv/bin/python deployment_check.py
