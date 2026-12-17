#!/usr/bin/env bash
set -euo pipefail

TARGET="${1:-http://localhost/api/status}"
REQUESTS="${2:-500}"

command -v hey >/dev/null || {
  echo "Install 'hey' first: https://github.com/rakyll/hey"
  exit 1
}

hey -n "$REQUESTS" -c 20 "$TARGET"
