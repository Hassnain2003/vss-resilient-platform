import subprocess

import pytest
from fastapi.testclient import TestClient

from app.main import COMPOSE_PROJECT_NAME, VSS_COMPOSE_DIR, app, create_session_token


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_is_healthy(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_status_reports_operational(client):
    response = client.get("/api/status")
    assert response.status_code in (200, 503)


def test_service_health_endpoint_returns_project_components(client):
    response = client.get("/api/operations/services")
    assert response.status_code == 200
    services = response.json()
    assert {service["id"] for service in services} == {
        "frontend",
        "backend",
        "database",
        "nginx",
        "prometheus",
        "grafana",
        "cadvisor",
    }
    assert all(service["status"] in {"online", "offline"} for service in services)


def test_login_sets_valid_session(client):
    response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "admin"},
    )
    assert response.status_code == 200

    session_response = client.get("/api/auth/session")
    assert session_response.json() == {"authenticated": True, "username": "admin"}


def test_scale_uses_explicit_compose_project_and_verifies_replicas(client, monkeypatch):
    client.cookies.set("vss_session", create_session_token("admin"))
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        if command[:3] == ["docker", "service", "inspect"]:
            return subprocess_result(command, 1, stderr="no swarm service")
        if "up" in command:
            return subprocess_result(command, 0)
        if "ps" in command:
            return subprocess_result(command, 0, stdout="one\ntwo\nthree\nfour\nfive\n")
        raise AssertionError(f"Unexpected command: {command}")

    monkeypatch.setattr("app.main.subprocess.run", fake_run)

    response = client.post("/api/operations/scale?replicas=5")

    assert response.status_code == 200
    assert response.json() == {"status": "requested", "replicas": 5}
    expected_compose_prefix = [
        "docker",
        "compose",
        "-p",
        "vssproject",
        "--project-directory",
        VSS_COMPOSE_DIR,
        "-f",
        f"{VSS_COMPOSE_DIR}/docker-compose.yml",
    ]
    assert commands[1][:len(expected_compose_prefix)] == expected_compose_prefix
    assert commands[2] == expected_compose_prefix + ["ps", "-q", "backend"]


def test_scale_returns_docker_command_error(client, monkeypatch):
    client.cookies.set("vss_session", create_session_token("admin"))

    def fake_run(command, **kwargs):
        if command[:3] == ["docker", "service", "inspect"]:
            return subprocess_result(command, 1, stderr="no swarm service")
        return subprocess_result(command, 1, stderr="permission denied")

    monkeypatch.setattr("app.main.subprocess.run", fake_run)

    response = client.post("/api/operations/scale?replicas=5")

    assert response.status_code == 503
    assert response.json()["detail"] == "permission denied"


def test_scale_returns_error_when_running_replica_count_mismatches(client, monkeypatch):
    client.cookies.set("vss_session", create_session_token("admin"))

    def fake_run(command, **kwargs):
        if command[:3] == ["docker", "service", "inspect"]:
            return subprocess_result(command, 1, stderr="no swarm service")
        if "up" in command:
            return subprocess_result(command, 0)
        if "ps" in command:
            return subprocess_result(command, 0, stdout="one\ntwo\n")
        raise AssertionError(f"Unexpected command: {command}")

    monkeypatch.setattr("app.main.subprocess.run", fake_run)

    response = client.post("/api/operations/scale?replicas=5")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        f"Requested 5 backend replicas, but only 2 are running in Compose project "
        f"'{COMPOSE_PROJECT_NAME}'."
    )


def test_operations_summary_filters_by_project_and_backend_service(client, monkeypatch):
    client.cookies.set("vss_session", create_session_token("admin"))
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        return subprocess_result(
            command,
            0,
            stdout=(
                "one|vssproject-backend-1|Up 1 minute (healthy)\n"
                "two|vssproject-backend-2|Up 1 minute (healthy)\n"
            ),
        )

    monkeypatch.setattr("app.main.subprocess.run", fake_run)

    response = client.get("/api/operations/summary")

    assert response.status_code == 200
    assert response.json()["replica_target"] == 2
    assert commands[0][2:6] == [
        "--filter",
        f"label=com.docker.compose.project={COMPOSE_PROJECT_NAME}",
        "--filter",
        "label=com.docker.compose.service=backend",
    ]


def test_recovery_restores_stopped_compose_backend_and_keeps_replica_count(client, monkeypatch):
    client.cookies.set("vss_session", create_session_token("admin"))
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        if command[:3] == ["docker", "service", "inspect"]:
            return subprocess_result(command, 1, stderr="no swarm service")
        if command[:2] == ["docker", "ps"]:
            return subprocess_result(command, 0, stdout="one\ntwo\nthree\n")
        if command[:2] == ["docker", "stop"]:
            return subprocess_result(command, 0, stdout="one\n")
        if "up" in command:
            return subprocess_result(command, 0)
        if "ps" in command:
            return subprocess_result(command, 0, stdout="one\ntwo\nthree\n")
        raise AssertionError(f"Unexpected command: {command}")

    monkeypatch.setattr("app.main.subprocess.run", fake_run)

    response = client.post("/api/operations/recover")

    assert response.status_code == 200
    assert response.json() == {
        "status": "recovered",
        "container": "one",
        "replicas": 3,
    }
    assert commands[1][2:] == [
        "--format",
        "{{.ID}}",
        "--filter",
        f"label=com.docker.compose.project={COMPOSE_PROJECT_NAME}",
        "--filter",
        "label=com.docker.compose.service=backend",
    ]
    assert commands[2] == ["docker", "stop", "one"]
    assert commands[3][-5:] == ["up", "-d", "--scale", "backend=3", "backend"]


def subprocess_result(command, returncode, stdout="", stderr=""):
    return subprocess.CompletedProcess(
        command,
        returncode,
        stdout=stdout,
        stderr=stderr,
    )
