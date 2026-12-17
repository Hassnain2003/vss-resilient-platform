#!/usr/bin/env bash
set -euo pipefail

MANAGER_IP="${1:-}"
JOIN_TOKEN="${2:-}"
if [[ -z "$MANAGER_IP" || -z "$JOIN_TOKEN" ]]; then
  echo "Usage: $0 <manager-private-ip> <worker-join-token>"
  exit 1
fi

sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"

sudo docker swarm join --token "$JOIN_TOKEN" "$MANAGER_IP:2377"
