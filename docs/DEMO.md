# Live Demonstration

## Before grading

1. Deploy and verify all services:

```bash
docker stack deploy -c docker-compose.yml vss
docker stack services vss
```

2. Open the application, Grafana, and Prometheus.
3. Verify two backend replicas:

```bash
docker service ps vss_backend
```

4. Rehearse every step twice and retain a recording.

## 1. Load balancing

Refresh the application several times. The displayed hostname changes as requests reach different backend replicas.

For a stronger count, run:

```bash
for i in $(seq 1 20); do curl -fsS http://localhost:8080/api/status; echo; done
```

The output should contain more than one hostname.

## 2. Automatic recovery

Stop one backend container:

```bash
bash scripts/failure-test.sh
```

Then observe:

```bash
docker service ps vss_backend
curl -fsS http://localhost:8080/api/status
```

Swarm should replace the stopped task without manual service recreation.

For the local Compose dashboard, open **Operations** and select **Stop one backend
container**. The controller stops a backend and asks Compose to restore the previous
replica count; confirm that all backend containers become healthy again in the Overview.

Use **Run 24 requests** in Operations or Overview to show the unique backend hostnames
that served the test traffic.

## 3. Horizontal scaling

Scale the backend to five replicas:

```bash
bash scripts/scale.sh 5
docker service ps vss_backend
```

Show CPU/request activity in Grafana and scale back to two:

```bash
bash scripts/scale.sh 2
```

## 4. Rolling update

Change a visible frontend or API value and push to `main`. GitHub Actions should test,
build, publish, and deploy the images. During deployment, repeatedly request:

```bash
watch -n 1 curl -fsS http://localhost:8080/api/status
```

The update should remain available because the stack uses `start-first` rolling updates.

## 5. Monitoring and alert

Open Grafana and show:

- container CPU
- container memory
- healthy backend task count
- backend request rate

In Prometheus, stop backend replicas or reduce the service to zero temporarily to trigger
`BackendDown`, then restore replicas.
