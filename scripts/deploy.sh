#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${STACK_NAME:-vss}"
TAG="${TAG:-$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"

docker compose build

if [[ -n "${DOCKERHUB_USERNAME:-}" ]]; then
  echo "$DOCKERHUB_TOKEN" | docker login -u "$DOCKERHUB_USERNAME" --password-stdin
  export TAG DOCKERHUB_USERNAME
  docker compose push
fi

export TAG DOCKERHUB_USERNAME
docker stack deploy -c docker-compose.yml "$STACK_NAME"

echo "Waiting for services..."
sleep 8
docker stack services "$STACK_NAME"
