#!/usr/bin/env bash

set -euo pipefail

# プロジェクトのルートディレクトリに移動
cd "$(dirname "$0")/.."

# Dockerの起動確認
if ! docker info >/dev/null 2>&1; then
	echo "Dockerが起動していません。Docker Desktopを起動してください。"
	exit 1
fi

# Dockerコンテナの起動
echo "Starting containers..."

docker compose \
	--env-file .env \
	-f docker/docker-compose.yml \
	up -d --wait

# コンテナの状態確認
echo ""
echo "Container status:"

docker compose \
	--env-file .env \
	-f docker/docker-compose.yml \
	ps

echo ""
echo "Frontend:       http://localhost:5173"
echo "Management API: http://localhost:8001/docs"
echo "Search API:     http://localhost:8002/docs"
echo "Generation API: http://localhost:8003/docs"
echo "OpenSearch:     http://localhost:9200"
