#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

TAG="${1:-previous}"
echo "Rolling back api and worker to tag: ${TAG}"
IMAGE_TAG="${TAG}" docker compose up -d --no-build api worker
docker compose ps