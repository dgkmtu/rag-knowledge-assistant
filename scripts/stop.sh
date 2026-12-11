#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

echo "Stopping containers..."

docker compose \
    --env-file .env \
    -f docker/docker-compose.yml \
    stop

echo "Containers stopped."
