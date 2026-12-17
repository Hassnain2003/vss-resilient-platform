#!/usr/bin/env bash
set -euo pipefail

REPLICAS="${1:-5}"
STACK_NAME="${STACK_NAME:-vss}"

docker service scale "${STACK_NAME}_backend=${REPLICAS}"
