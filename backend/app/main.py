import os
import socket
import time
import subprocess
import uuid
import urllib.parse
import urllib.request
import hashlib
import hmac
import base64
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, ConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from starlette.responses import Response

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://app:app_password@postgres:5432/appdb",
)
INSTANCE_NAME = os.getenv("INSTANCE_NAME", socket.gethostname())
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")
SESSION_COOKIE = "vss_session"
SESSION_SECRET = os.getenv("SESSION_SECRET", "change-this-session-secret")
COMPOSE_PROJECT_NAME = os.getenv("COMPOSE_PROJECT_NAME", "vssproject")
VSS_COMPOSE_DIR = os.getenv("VSS_COMPOSE_DIR", "/workspace")
logger = logging.getLogger(__name__)

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=10)


class Base(DeclarativeBase):
    pass


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str] = mapped_column(nullable=False, default="")


class ItemCreate(BaseModel):
    title: str
    description: str = ""


class ItemUpdate(BaseModel):
    title: str
    description: str = ""


class LoginRequest(BaseModel):
    username: str
    password: str


class ItemResponse(ItemCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


REQUEST_COUNT = Counter(
    "vss_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "vss_http_request_duration_seconds",
    "HTTP request duration",
    ["method", "path"],
)
READY = Gauge("vss_backend_ready", "Whether the backend is ready")


@asynccontextmanager
async def lifespan(app: FastAPI):
    for attempt in range(12):
        try:
            Base.metadata.create_all(engine)
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            READY.set(1)
            break
        except Exception as exc:
            READY.set(0)
            if attempt == 11:
                raise RuntimeError("Database did not become ready") from exc
            time.sleep(2)
    yield
    engine.dispose()


app = FastAPI(
    title="VSS Resilient API",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def create_session_token(username: str) -> str:
    expires = int(time.time()) + 12 * 60 * 60
    payload = f"{username}.{expires}".encode()
    encoded = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(SESSION_SECRET.encode(), encoded.encode(), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def verify_session_token(token: str | None) -> str | None:
    if not token or "." not in token:
        return None
    encoded, signature = token.rsplit(".", 1)
    expected = hmac.new(SESSION_SECRET.encode(), encoded.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        payload = base64.urlsafe_b64decode(padded).decode()
        username, expires_text = payload.rsplit(".", 1)
        if int(expires_text) < time.time():
            return None
        if username != ADMIN_USERNAME:
            return None
        return username
    except Exception:
        return None


def require_admin(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    username = verify_session_token(token)
    if not username:
        raise HTTPException(status_code=401, detail="Administrator login required")
    return username


def record_event(action: str, detail: str):
    EVENTS.insert(0, {
        "id": str(uuid.uuid4()),
        "action": action,
        "detail": detail,
        "instance": INSTANCE_NAME,
        "timestamp": time.time(),
    })
    del EVENTS[100:]


EVENTS: list[dict] = []


@app.middleware("http")
async def record_request(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - started
    path = request.url.path
    REQUEST_COUNT.labels(request.method, path, str(response.status_code)).inc()
    REQUEST_LATENCY.labels(request.method, path).observe(elapsed)
    return response


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "instance": INSTANCE_NAME,
        "hostname": socket.gethostname(),
        "timestamp": time.time(),
    }


@app.get("/ready")
def ready():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready", "instance": INSTANCE_NAME}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc


@app.post("/api/auth/login")
def login(payload: LoginRequest):
    if payload.username != ADMIN_USERNAME or payload.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_session_token(payload.username)
    response = Response('{"authenticated":true}')
    response.headers["content-type"] = "application/json"
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        max_age=12 * 60 * 60,
    )
    record_event("Login", f"{payload.username} authenticated")
    return response


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"authenticated": False}


@app.get("/api/auth/session")
def session(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    username = verify_session_token(token)
    if username:
        return {"authenticated": True, "username": username}
    return {"authenticated": False, "username": None}


@app.get("/api/events")
def events():
    return EVENTS


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/status")
def status():
    try:
        with engine.connect() as connection:
            item_count = connection.execute(text("SELECT COUNT(*) FROM items")).scalar_one()
        return {
            "status": "operational",
            "instance": INSTANCE_NAME,
            "hostname": socket.gethostname(),
            "item_count": item_count,
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc


@app.get("/api/items", response_model=list[ItemResponse])
def list_items():
    with Session(engine) as session:
        return session.query(Item).order_by(Item.id).all()


@app.post("/api/items", response_model=ItemResponse, status_code=201)
def create_item(payload: ItemCreate):
    with Session(engine) as session:
        item = Item(title=payload.title, description=payload.description)
        session.add(item)
        session.commit()
        session.refresh(item)
        record_event("Item created", item.title)
        return item


@app.put("/api/items/{item_id}", response_model=ItemResponse)
def update_item(item_id: int, payload: ItemUpdate):
    with Session(engine) as session:
        item = session.get(Item, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found")
        item.title = payload.title
        item.description = payload.description
        session.commit()
        session.refresh(item)
        record_event("Item updated", item.title)
        return item


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    with Session(engine) as session:
        item = session.get(Item, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found")
        title = item.title
        session.delete(item)
        session.commit()
        record_event("Item deleted", title)


@app.get("/api/operations/summary")
def operations_summary():
    summary = {
        "orchestrator": "Docker Compose" if not os.path.exists("/.dockerenv") else "Docker",
        "replica_target": 2,
        "containers": [],
    }
    try:
        result = subprocess.run(
            [
                "docker",
                "ps",
                "--filter",
                f"label=com.docker.compose.project={COMPOSE_PROJECT_NAME}",
                "--filter",
                "label=com.docker.compose.service=backend",
                "--format",
                "{{.ID}}|{{.Names}}|{{.Status}}",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "Could not inspect backend containers"
            logger.error("Could not inspect backend containers: %s", detail)
            raise HTTPException(status_code=503, detail=detail)
        summary["containers"] = [
            {"id": line.split("|", 1)[0], "name": line.split("|", 2)[1], "status": line.split("|", 2)[2]}
            for line in result.stdout.strip().splitlines()
            if "|" in line
        ]
        summary["replica_target"] = len(summary["containers"])
    except subprocess.TimeoutExpired as exc:
        logger.exception("Timed out while inspecting backend containers")
        raise HTTPException(status_code=504, detail="Timed out while checking backend replicas") from exc
    except OSError as exc:
        logger.exception("Could not run Docker while inspecting backend containers")
        raise HTTPException(status_code=503, detail=f"Could not run Docker: {exc}") from exc
    return summary


@app.get("/api/operations/services")
def operations_services():
    checks = [
        ("frontend", "Frontend", "http://frontend/"),
        ("backend", "Backend API", "http://backend:8000/ready"),
        ("nginx", "Nginx", "http://nginx/health"),
        ("prometheus", "Prometheus", "http://prometheus:9090/-/healthy"),
        ("grafana", "Grafana", "http://grafana:3000/api/health"),
        ("cadvisor", "cAdvisor", "http://cadvisor:8080/healthz"),
    ]
    services = []
    for service_id, name, url in checks:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                status = "online" if 200 <= response.status < 400 else "offline"
                detail = f"HTTP {response.status}"
        except Exception as exc:
            status = "offline"
            detail = str(exc.reason) if hasattr(exc, "reason") else "Health check failed"
        services.append({
            "id": service_id,
            "name": name,
            "status": status,
            "detail": detail,
        })

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_status, database_detail = "online", "PostgreSQL connection ready"
    except Exception:
        database_status, database_detail = "offline", "PostgreSQL connection failed"
    services.insert(2, {
        "id": "database",
        "name": "Database",
        "status": database_status,
        "detail": database_detail,
    })
    return services


@app.post("/api/operations/scale", dependencies=[Depends(require_admin)])
def scale_backend(replicas: int):
    if replicas not in (1, 2, 3, 5):
        raise HTTPException(status_code=400, detail="Choose 1, 2, 3, or 5 replicas")
    try:
        swarm = subprocess.run(
            ["docker", "service", "inspect", "vss_backend"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        is_swarm = swarm.returncode == 0
        if is_swarm:
            command = ["docker", "service", "scale", f"vss_backend={replicas}"]
        else:
            compose_command = [
                "docker",
                "compose",
                "-p",
                COMPOSE_PROJECT_NAME,
                "--project-directory",
                VSS_COMPOSE_DIR,
                "-f",
                f"{VSS_COMPOSE_DIR}/docker-compose.yml",
            ]
            command = compose_command + [
                "up",
                "-d",
                "--scale",
                f"backend={replicas}",
                "backend",
            ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "Docker operation failed"
            logger.error("Backend scaling command failed (exit %s): %s", result.returncode, detail)
            raise HTTPException(status_code=503, detail=detail)
        if not is_swarm:
            verify_command = compose_command + ["ps", "-q", "backend"]
            verification = subprocess.run(
                verify_command,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if verification.returncode != 0:
                detail = verification.stderr.strip() or verification.stdout.strip() or "Could not verify running backend replicas"
                logger.error("Backend replica verification failed: %s", detail)
                raise HTTPException(status_code=503, detail=detail)
            running_replicas = len([line for line in verification.stdout.splitlines() if line.strip()])
            if running_replicas != replicas:
                detail = (
                    f"Requested {replicas} backend replicas, but only "
                    f"{running_replicas} are running in Compose project "
                    f"'{COMPOSE_PROJECT_NAME}'."
                )
                logger.error(detail)
                raise HTTPException(status_code=503, detail=detail)
    except subprocess.TimeoutExpired as exc:
        logger.exception("Backend scaling command timed out")
        raise HTTPException(status_code=504, detail="Docker scaling command timed out") from exc
    except HTTPException:
        raise
    except OSError as exc:
        logger.exception("Could not run Docker scaling command")
        raise HTTPException(status_code=503, detail=f"Could not run Docker: {exc}") from exc
    record_event("Scale requested", f"Backend replicas set to {replicas}")
    return {"status": "requested", "replicas": replicas}


@app.post("/api/operations/recover", dependencies=[Depends(require_admin)])
def recover_backend():
    try:
        swarm = subprocess.run(
            ["docker", "service", "inspect", "vss_backend"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        is_swarm = swarm.returncode == 0
        container_command = ["docker", "ps", "--format", "{{.ID}}"]
        if is_swarm:
            container_command += ["--filter", "name=vss_backend"]
        else:
            container_command += [
                "--filter",
                f"label=com.docker.compose.project={COMPOSE_PROJECT_NAME}",
                "--filter",
                "label=com.docker.compose.service=backend",
            ]
        result = subprocess.run(
            container_command,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "Could not inspect backend containers"
            logger.error("Could not inspect backend containers for recovery: %s", detail)
            raise HTTPException(status_code=503, detail=detail)
        container_ids = [line for line in result.stdout.splitlines() if line.strip()]
        if not container_ids:
            raise HTTPException(status_code=404, detail="No running backend container found")
        container_id = container_ids[0]
        stopped = subprocess.run(
            ["docker", "stop", container_id],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if stopped.returncode != 0:
            detail = stopped.stderr.strip() or stopped.stdout.strip() or "Could not stop backend container"
            logger.error("Could not stop backend container %s: %s", container_id, detail)
            raise HTTPException(status_code=503, detail=detail)

        if not is_swarm:
            compose_command = [
                "docker",
                "compose",
                "-p",
                COMPOSE_PROJECT_NAME,
                "--project-directory",
                VSS_COMPOSE_DIR,
                "-f",
                f"{VSS_COMPOSE_DIR}/docker-compose.yml",
            ]
            restored = subprocess.run(
                compose_command + [
                    "up",
                    "-d",
                    "--scale",
                    f"backend={len(container_ids)}",
                    "backend",
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if restored.returncode != 0:
                detail = restored.stderr.strip() or restored.stdout.strip() or "Could not restore backend replicas"
                logger.error("Could not restore backend replicas after recovery test: %s", detail)
                raise HTTPException(status_code=503, detail=detail)
            verification = subprocess.run(
                compose_command + ["ps", "-q", "backend"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if verification.returncode != 0:
                detail = verification.stderr.strip() or verification.stdout.strip() or "Could not verify backend recovery"
                logger.error("Could not verify backend recovery: %s", detail)
                raise HTTPException(status_code=503, detail=detail)
            recovered_replicas = len([line for line in verification.stdout.splitlines() if line.strip()])
            if recovered_replicas != len(container_ids):
                detail = (
                    f"Recovery stopped {container_id[:12]}, but only {recovered_replicas} of "
                    f"{len(container_ids)} backend replicas are running."
                )
                logger.error(detail)
                raise HTTPException(status_code=503, detail=detail)
        else:
            recovered_replicas = len(container_ids)
    except subprocess.TimeoutExpired as exc:
        logger.exception("Backend recovery command timed out")
        raise HTTPException(status_code=504, detail="Docker recovery command timed out") from exc
    except HTTPException:
        raise
    except OSError as exc:
        logger.exception("Could not run Docker recovery command")
        raise HTTPException(status_code=503, detail=f"Could not run Docker: {exc}") from exc
    record_event("Recovery test", f"Recovered backend after stopping container {container_id[:12]}")
    return {
        "status": "recovered" if not is_swarm else "stopped",
        "container": container_id[:12],
        "replicas": recovered_replicas,
    }


@app.get("/api/metrics/summary")
def metrics_summary():
    prometheus_url = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
    queries = {
        "backend_up": 'sum(up{job="backend"})',
        "request_rate": "sum(rate(vss_http_requests_total[1m]))",
        "cpu_usage": "sum(rate(process_cpu_seconds_total[1m]))",
        "memory_usage": "sum(process_resident_memory_bytes)",
    }
    result = {}
    for name, query in queries.items():
        try:
            url = f"{prometheus_url}/api/v1/query?" + urllib.parse.urlencode({"query": query})
            with urllib.request.urlopen(url, timeout=3) as response:
                payload = __import__("json").loads(response.read().decode())
            values = payload.get("data", {}).get("result", [])
            result[name] = float(values[0]["value"][1]) if values else 0.0
        except Exception:
            result[name] = 0.0
    return result


@app.post("/api/demo/reset", dependencies=[Depends(require_admin)])
def reset_demo():
    with Session(engine) as session:
        session.query(Item).delete()
        seeds = [
            Item(title="Load balancer check", description="Verify traffic distribution across backend replicas."),
            Item(title="Failure recovery", description="Stop one container and watch Docker Swarm replace it."),
            Item(title="Horizontal scaling", description="Scale the backend from two replicas to five."),
            Item(title="Rolling update", description="Push code and observe a zero-downtime deployment."),
            Item(title="Monitoring review", description="Inspect CPU, memory, requests, and downtime alerts."),
        ]
        session.add_all(seeds)
        session.commit()
    record_event("Demo reset", "Seed data restored")
    return {"status": "reset", "items": len(seeds)}
