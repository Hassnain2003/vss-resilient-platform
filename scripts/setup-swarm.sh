#!/usr/bin/env bash
set -euo pipefail

MANAGER_IP="${1:-}"
if [[ -z "$MANAGER_IP" ]]; then
  echo "Usage: $0 <manager-private-ip>"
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

if ! sudo docker info --format '{{.Swarm.LocalNodeState}}' | grep -q active; then
  sudo docker swarm init --advertise-addr "$MANAGER_IP"
fi

echo "Manager setup complete."
echo "Run this on the manager to retrieve worker join command:"
echo "  docker swarm join-token worker"
