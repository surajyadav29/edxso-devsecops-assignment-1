#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

docker compose pull postgres redis prometheus grafana || true
docker compose up -d --build
docker compose ps