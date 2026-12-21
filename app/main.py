"""Task API - a small to-do list service used to practise deployment and observability.

Business endpoints : GET/POST /tasks, GET/DELETE /tasks/{task_id}
Operations         : GET /health (liveness), GET /metrics (Prometheus)
Demo helpers       : GET /simulate/slow, GET /simulate/error (create slow and failing requests on purpose)
"""
import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

from app.logging_config import setup_logging

SERVICE_NAME = os.getenv("SERVICE_NAME", "task-api")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
OWNER = os.getenv("STUDENT_NAME", "unknown")

setup_logging()
log = logging.getLogger(SERVICE_NAME)

STARTED_AT = time.time()


@asynccontextmanager
async def lifespan(_: FastAPI):
    log.info("service started", extra={"version": APP_VERSION, "owner": OWNER})
    yield
    log.info("service stopping")


app = FastAPI(title="Task API", version=APP_VERSION, lifespan=lifespan)

# ---- Prometheus metrics -------------------------------------------------------------
REQUESTS = Counter(
    "http_requests_total", "Total HTTP requests handled", ["method", "path", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
TASKS_IN_STORE = Gauge("tasks_in_store", "Number of tasks currently stored")

# ---- In-memory storage (enough for a demo service) ---------------------------------------
tasks: dict[int, dict] = {}
_next_id = 1


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    done: bool = False


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    """Measure every request: count it, time it and write one structured log line."""
    start = time.perf_counter()
    try:
        response = await call_next(request)
        status = response.status_code
    except Exception:  # an unhandled error inside an endpoint
        status = 500
        log.exception("unhandled error", extra={"method": request.method, "url": request.url.path})
        response = JSONResponse(status_code=500, content={"detail": "internal server error"})

    duration = time.perf_counter() - start
    route = request.scope.get("route")
    path = route.path if route else "unmatched"  # template like /tasks/{task_id}: keeps label count small

    if path != "/metrics":
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(request.method, path).observe(duration)
        level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
        log.log(
            level,
            "request completed",
            extra={
                "method": request.method,
                "path": path,
                "status": status,
                "duration_ms": round(duration * 1000, 2),
            },
        )
    return response


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": APP_VERSION,
        "owner": OWNER,
        "uptime_seconds": round(time.time() - STARTED_AT, 1),
    }


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/tasks")
def list_tasks() -> list[dict]:
    return list(tasks.values())


@app.post("/tasks", status_code=201)
def create_task(task: TaskIn) -> dict:
    global _next_id
    item = {"id": _next_id, "title": task.title, "done": task.done}
    tasks[_next_id] = item
    _next_id += 1
    TASKS_IN_STORE.set(len(tasks))
    log.info("task created", extra={"task_id": item["id"]})
    return item


@app.get("/tasks/{task_id}")
def get_task(task_id: int) -> dict:
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="task not found")
    return tasks[task_id]


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int) -> Response:
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="task not found")
    del tasks[task_id]
    TASKS_IN_STORE.set(len(tasks))
    log.info("task deleted", extra={"task_id": task_id})
    return Response(status_code=204)


@app.get("/simulate/slow")
async def simulate_slow(seconds: float = 1.5) -> dict:
    """Waits on purpose so slow responses show up in the latency graphs."""
    seconds = max(0.0, min(seconds, 5.0))
    await asyncio.sleep(seconds)
    if seconds >= 1:
        log.warning("slow request simulated", extra={"seconds": seconds})
    return {"slept_seconds": seconds}


@app.get("/simulate/error")
def simulate_error() -> dict:
    """Fails on purpose so error logs and the error-rate panel have data."""
    raise RuntimeError("simulated failure for observability demo")
