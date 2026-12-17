# VSS Resilient Container Platform

[![CI](https://github.com/Hassnain2003/vss-resilient-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Hassnain2003/vss-resilient-platform/actions/workflows/ci.yml)

A container orchestration and observability project with a React control center, FastAPI services, PostgreSQL persistence, and Docker Compose / Swarm deployment. Demonstrates replica scaling, recovery, rolling updates, and monitoring through a working three-tier application.

## Features

- Live service status, records, load testing, and activity views.
- Administrator sessions for replica scaling and container recovery.
- Dedicated scaling controller keeps operations available while backend replicas change.
- Nginx routing with Docker DNS refresh for backend replicas.
- Persistent PostgreSQL storage, container health checks, and resource limits.
- Prometheus metrics, cAdvisor telemetry, and provisioned Grafana dashboards.
- GitHub Actions tests and builds, with optional Docker Hub publishing and SSH deployment.

## Architecture

```mermaid
flowchart TD
  Browser --> Nginx
  Nginx --> Frontend[React replicas]
  Nginx --> Backend[FastAPI replicas]
  Nginx --> Controller[Scaling controller]
  Backend --> PostgreSQL
  Controller --> Docker[Docker Engine]
  Backend --> Prometheus
  cAdvisor --> Prometheus
  Prometheus --> Grafana
```

## Quick start

Requirements: Linux or a Linux VM, Docker Engine with Compose v2, and access to the Docker daemon. Host Python and Node installations are optional when using containers.

```bash
git clone https://github.com/Hassnain2003/vss-resilient-platform.git
cd vss-resilient-platform
cp .env.example .env
# Edit .env and set ADMIN_PASSWORD and SESSION_SECRET.
docker compose up -d --build
```

| Service | Local address |
| --- | --- |
| Control center | http://localhost:8080 |
| API status | http://localhost:8080/api/status |
| Health | http://localhost:8080/health |
| Grafana | http://localhost:3001 |
| Prometheus | http://localhost:9091 |

Use ADMIN_USERNAME and ADMIN_PASSWORD from .env to log in. Grafana initially uses admin / admin. Without environment overrides, the application also defaults to admin / admin.

```bash
docker compose ps
docker compose logs -f backend
docker compose down
```

Named volumes preserve database and Grafana data. Adding -v deletes those volumes; the existing make down target also deletes them.

## Configuration

| Setting | Purpose |
| --- | --- |
| ADMIN_USERNAME / ADMIN_PASSWORD | Administrator credentials |
| SESSION_SECRET | Shared session signing secret |
| APP_PORT | Application port; default 8080 |
| GRAFANA_PORT | Grafana port; default 3001 |
| PROMETHEUS_PORT | Prometheus port; default 9091 |
| COMPOSE_PROJECT_NAME | Controller project identifier; default vssproject |
| DOCKERHUB_USERNAME / TAG | Image namespace and tag |

Keep the Compose project name consistent with the controller configuration so operations target the correct containers.

## Development and validation

Backend tests require a reachable PostgreSQL database. CI provisions its own PostgreSQL service.

```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
# Set DATABASE_URL to your PostgreSQL connection URL.
cd backend
.venv/bin/pytest -q
cd ../frontend
npm ci
npm run lint
npm run build
cd ..
docker compose config --quiet
```

For UI development, run npm run dev inside frontend. Use the full Compose stack for integrated API routing.

## CI and deployment

Pushes to main and pull requests run backend tests, the frontend build, and Compose validation. Publishing and remote deployment are opt-in: set the repository Actions variable ENABLE_DEPLOYMENT to true after configuring these repository secrets:

- DOCKERHUB_USERNAME and DOCKERHUB_TOKEN
- SWARM_HOST, SWARM_USER, and SWARM_SSH_KEY

The deployment job expects a prepared Swarm manager and checkout at /opt/vss-project. Review host paths, service placement, registry access, and credentials before using the stack across nodes. See the setup guide below.

## Repository structure

| Path | Contents |
| --- | --- |
| backend/ | FastAPI application, tests, and Dockerfile |
| frontend/ | React control center and Vite build |
| nginx/ | Reverse proxy configuration |
| monitoring/ | Prometheus rules and Grafana provisioning |
| scripts/ | Cluster setup, deployment, scaling, and demo helpers |
| docs/ | Architecture, setup, demonstration, and evaluation |
| .github/workflows/ | CI and optional deployment |

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Setup](docs/SETUP.md)
- [Demonstration](docs/DEMO.md)
- [Evaluation](docs/EVALUATION.md)
- [Work distribution](docs/WORK_DISTRIBUTION.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)

## Operational scope

This is an educational demonstration stack. The backend and controller mount the Docker socket, granting broad host control. Use trusted development hosts. Replace demo database and Grafana credentials, restrict monitoring access, and configure TLS before shared deployment. PostgreSQL and the ingress proxy remain single points of failure; application replicas alone do not provide database or ingress high availability.
