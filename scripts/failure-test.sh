#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${STACK_NAME:-vss}"
SERVICE="${STACK_NAME}_backend"

CONTAINER_ID="$(docker ps --filter "name=${SERVICE}" --format '{{.ID}}' | head -n 1)"
if [[ -z "$CONTAINER_ID" ]]; then
  echo "No backend container found."
  exit 1
fi

echo "Stopping $CONTAINER_ID"
docker stop "$CONTAINER_ID"
echo "Waiting for Swarm to replace the task..."
sleep 12
docker service ps "$SERVICE" --no-trunc
