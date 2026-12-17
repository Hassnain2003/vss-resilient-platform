# Local and VM Setup

## Local Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Open:

- Application: http://localhost:8080
- Grafana: http://localhost:3001
- Prometheus: http://localhost:9091
- API status: http://localhost:8080/api/status

Grafana default credentials are `admin` / `admin`.
The VSS Control Center administrator login also defaults to `admin` / `admin`.
Set `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `SESSION_SECRET` in `.env` before use
on a shared system.

## Ubuntu VM cluster

1. Create two or three Ubuntu Server 24.04 VMs.
2. Give the manager a stable private IP address.
3. On every VM, allow TCP 22 and the cluster ports below:
   - TCP 2377: Swarm management
   - TCP 7946: node communication
   - UDP 7946: node communication
   - UDP 4789: overlay networking
   - TCP 80: application
   - TCP 3000: Grafana
   - TCP 9090: Prometheus
4. On the manager:

```bash
bash scripts/setup-swarm.sh <manager-private-ip>
docker swarm join-token worker
docker node ls
```

5. On each worker:

```bash
bash scripts/setup-worker.sh <manager-private-ip> <worker-join-token>
```

6. Clone the project on the manager:

```bash
sudo mkdir -p /opt/vss-project
sudo chown "$USER":"$USER" /opt/vss-project
git clone https://github.com/Hassnain2003/vss-resilient-platform.git /opt/vss-project
cd /opt/vss-project
DOCKERHUB_USERNAME=<account> DOCKERHUB_TOKEN=<token> bash scripts/deploy.sh
```

## GitHub Actions secrets

Create these repository secrets:

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`
- `SWARM_HOST`
- `SWARM_USER`
- `SWARM_SSH_KEY`

Set the repository Actions variable ENABLE_DEPLOYMENT=true after provisioning the deployment host and secrets. Tests and builds run without it.
