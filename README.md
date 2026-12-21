# Task API – From Code to Production

ESOF401 Software Deployment and Maintenance – Final Project
**Student:** Şiyar Gör

A small to-do list web API that is **packaged** with Docker, **built, tested and packaged automatically** with GitHub Actions, **monitored** with Prometheus + Grafana, and whose **logs** are collected with Grafana Loki (bonus tool).

| Phase | Tool | Where |
|---|---|---|
| Packaging | Docker + Docker Compose | `Dockerfile`, `docker-compose.yml` |
| Deployment (CI/CD) | GitHub Actions | `.github/workflows/ci-cd.yml` |
| Monitoring | Prometheus + Grafana | `monitoring/` |
| Logging (bonus) | Grafana Loki + Grafana Alloy | `logging/` |

## Architecture

![Architecture diagram](docs/architecture.png)

Text version (the diagram source is `docs/architecture.html`):

```
 developer ──git push──▶ GitHub ──▶ GitHub Actions: build → test → package → push image (ghcr.io)

 ┌──────────────────────────── docker compose ────────────────────────────┐
 │                                                                         │
 │   Task API (:8000) ──/metrics──▶ Prometheus (:9090) ──▶ Grafana (:3000) │
 │        │ JSON logs on stdout                               ▲            │
 │        ▼                                                   │            │
 │   Docker ──▶ Grafana Alloy (:12345) ──push──▶ Loki (:3100) ─┘            │
 └─────────────────────────────────────────────────────────────────────────┘
```

## Requirements

- Docker Desktop (or Docker Engine with the Compose plugin)
- At least 8 GB RAM
- Python 3.12 only if you want to run the tests without Docker

## Quick start

```bash
git clone https://github.com/thekurdo/esof401-deploy-and-observe.git
cd esof401-deploy-and-observe
cp .env.example .env          # optional: set your name and a Grafana admin password
docker compose up -d --build
```

Then open:

| Service | URL |
|---|---|
| Task API health | http://localhost:8000/health |
| Task API docs (Swagger) | http://localhost:8000/docs |
| Prometheus targets / alerts | http://localhost:9090/targets, http://localhost:9090/alerts |
| Grafana dashboard | http://localhost:3000 (opens the "Task API – Deploy & Observe" dashboard) |
| Grafana Alloy pipeline UI | http://localhost:12345 |

Grafana allows anonymous read-only viewing. To edit, log in as `admin` with the password from `.env` (default `change-me`).

### Generate traffic

```bash
python scripts/generate_traffic.py --rounds 60
```

The script sends normal requests, a few invalid ones (404 / 422 → `warning` logs), a few failing ones (`/simulate/error` → 500 + `error` logs) and a few slow ones (`/simulate/slow` → latency spike). After a minute the Grafana dashboard shows request rate, p95 latency, error rate and logs.

### Search logs

In Grafana → **Explore** → data source **Loki**:

```logql
{service="app"}                                  # all application logs
{service="app", level="error"}                   # only errors
{service="app"} | json | path="/tasks/{task_id}" # one endpoint
```

The dashboard also has a **Log level** drop-down that filters the log panel.

### Stop

```bash
docker compose down        # add -v to also delete stored metrics and logs
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/tasks` | List tasks |
| POST | `/tasks` | Create a task: `{"title": "...", "done": false}` |
| GET | `/tasks/{task_id}` | Get one task (404 if missing) |
| DELETE | `/tasks/{task_id}` | Delete a task |
| GET | `/health` | Health check used by Docker and the pipeline |
| GET | `/metrics` | Prometheus metrics |
| GET | `/simulate/slow?seconds=1.5` | Demo: slow response |
| GET | `/simulate/error` | Demo: server error |

## Tests

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt   # Windows: .venv\Scripts\pip
.venv/bin/pytest -v
```

The same tests run in the pipeline on every push.

## CI/CD pipeline

`.github/workflows/ci-cd.yml` runs on every push to `main`:

1. **Build** – install dependencies, compile and import the app
2. **Test** – run `pytest`, upload the test report
3. **Package** – build the Docker image, start it and call `/health` (smoke test), then push it to `ghcr.io/thekurdo/esof401-deploy-and-observe` tagged with the commit SHA and `latest`

## Project structure

```
app/                     application code (FastAPI)
tests/                   automated tests (pytest)
scripts/                 traffic generator
monitoring/prometheus/   scrape config + alert rules
monitoring/grafana/      data sources, dashboard provisioning, dashboard JSON
logging/loki/            Loki config
logging/alloy/           Alloy config (Docker logs → Loki)
Dockerfile, docker-compose.yml, .github/workflows/ci-cd.yml
```

## Security notes

No passwords or tokens are stored in the repository. The Grafana admin password comes from the `.env` file (ignored by git), and the pipeline uses the built-in `GITHUB_TOKEN` secret to push the image.
