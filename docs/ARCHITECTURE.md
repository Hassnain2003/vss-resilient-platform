# System Architecture

```text
Browser
  |
  v
Nginx :80
  |--------------------|------------------------|
  v                    v                        v
Frontend replicas      Backend replicas :8000   Scaling controller (1 replica)
  (React)              |----------------|       (Docker socket + project mount)
                       v                v
                    PostgreSQL       Prometheus metrics
                    :5432

Docker Swarm control plane
  - desired state
  - replica scheduling
  - restart/reschedule
  - rolling updates

cAdvisor -> Prometheus -> Grafana
GitHub Actions -> Docker Hub -> Swarm deployment
```

## Availability behavior

- PostgreSQL uses a named volume for persistent data.
- Backend and frontend services have multiple replicas.
- Docker health checks detect unhealthy processes.
- Swarm restarts failed containers and replaces failed tasks.
- Nginx refreshes Docker DNS for backend replicas so newly scaled instances receive traffic.
- Backend updates use `start-first` rolling deployment.
- Prometheus scrapes cAdvisor and each backend task.
- Grafana provisions a default Prometheus datasource and VSS dashboard.

The Operations tab sends scaling and recovery actions to a dedicated controller that
is not part of the backend service. In local Compose mode, it uses the explicit project
name (`vssproject` by default) and the project directory mounted at its host path. This
keeps Compose from creating a second project, preserves the requested replica count
after a recovery test, and prevents an action request from being terminated when backend
replicas are replaced. The summary counts containers by their Compose project and
service labels.
