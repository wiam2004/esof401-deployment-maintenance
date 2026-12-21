# University Assignment Tracker

[![CI](https://github.com/wiam2004/esof401-deployment-maintenance/actions/workflows/ci.yml/badge.svg)](https://github.com/wiam2004/esof401-deployment-maintenance/actions/workflows/ci.yml)

A small web application and REST API that helps university students manage their academic assignments.

Course: ESOF401 – Software Deployment and Maintenance
Student: Wiam Ben Abdelkrim Filali (20232022111)

## Features

- Web page with a two-week calendar, search and filters
- Create, list, update and delete assignments
- Assignment status: `pending`, `in_progress`, `completed`
- SQLite persistence
- Health check endpoint
- Structured JSON logging
- Automated tests with Pytest
- Docker image and Docker Compose setup with persistent storage
- GitHub Actions pipeline that builds, tests and packages every change
- Prometheus metrics for request count, request duration and HTTP errors
- Grafana dashboards provisioned automatically from the repository
- Searchable logs in Grafana Loki, with a filter by log level

## Tech Stack

- Python 3.13
- FastAPI
- HTML, CSS and JavaScript
- SQLite
- Pytest
- Docker and Docker Compose
- GitHub Actions
- Prometheus
- Grafana
- Grafana Loki and Grafana Alloy

## Web Page

![Web page with sample assignments](docs/screenshots/11-web-page.png)

The page is served by the application at http://localhost:8000. Its files are in `app/static`, and it uses the same API endpoints listed below. Status colours: yellow is in progress, green is completed and pink is late.

## Architecture

![System architecture](docs/architecture.png)

![Grafana dashboard](docs/screenshots/08-grafana-dashboard.png)

More screenshots are in `docs/screenshots`. The full project report is `Wiam_Ben_Abdelkrim_Filali_20232022111_ESOF401_Final.docx`.

## Run with Docker

Requires Docker Desktop (or Docker Engine) with Docker Compose.

```bash
git clone https://github.com/wiam2004/esof401-deployment-maintenance.git
cd esof401-deployment-maintenance
docker compose up --build
```

| Service | URL |
|---------|-----|
| Web page | http://localhost:8000 |
| API documentation | http://localhost:8000/docs |
| Grafana dashboard | http://localhost:3000 |
| Application logs | http://localhost:3000/d/application-logs |
| Prometheus | http://localhost:9090 |

Ports 8000, 9090 and 3000 must be free.

Run in the background and check the container status:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f app
```

Stop the application:

```bash
docker compose down
```

The SQLite database is stored in the named volume `assignment-data`, mounted at `/app/data`, so data is kept when containers are stopped, removed or rebuilt. To delete the data as well, run `docker compose down -v`.

The image runs as a non-root user and defines a health check that calls `/health` every 30 seconds.

## API Endpoints

| Method | Endpoint | Description | Success |
|--------|----------|-------------|---------|
| GET | `/` | Web page | 200 |
| GET | `/assignments` | List all assignments | 200 |
| POST | `/assignments` | Create an assignment | 201 |
| PATCH | `/assignments/{id}` | Update an assignment | 200 |
| DELETE | `/assignments/{id}` | Delete an assignment | 204 |
| GET | `/health` | Application health | 200 |
| GET | `/metrics` | Prometheus metrics | 200 |

Error responses: `400` empty update, `404` assignment not found, `422` invalid input, `503` database unavailable.

### Assignment fields

| Field | Type | Notes |
|-------|------|-------|
| id | integer | Generated |
| title | string | Required, 1–200 characters |
| course | string | Required, 1–100 characters |
| description | string | Optional, up to 2000 characters |
| due_date | date | Required, `YYYY-MM-DD` |
| status | string | `pending` (default), `in_progress`, `completed` |
| created_at | datetime | Generated, UTC |

## Example Requests

```bash
curl -X POST http://localhost:8000/assignments \
  -H "Content-Type: application/json" \
  -d '{"title": "Lab Report 3", "course": "ESOF401", "description": "Docker lab", "due_date": "2026-12-20"}'

curl http://localhost:8000/assignments

curl -X PATCH http://localhost:8000/assignments/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "completed"}'

curl -X DELETE http://localhost:8000/assignments/1
```

## Run Locally without Docker

Requires Python 3.13.

```bash
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install dependencies and start the server:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open the web page at http://localhost:8000 or the interactive API documentation at http://localhost:8000/docs.

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_PATH` | `data/assignments.db` | Location of the SQLite database file |
| `LOG_LEVEL` | `INFO` | Minimum log level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

## Running Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

Each test runs against its own temporary SQLite database, so local data is never modified.

## Logging

The application writes one JSON object per line to standard output.

```json
{"timestamp": "2026-12-11T13:38:12.792+00:00", "level": "WARNING", "logger": "assignment_tracker", "message": "Assignment not found", "event": "assignment_not_found", "assignment_id": 999}
```

| Level | Events |
|-------|--------|
| INFO | Startup and shutdown, assignment created, updated, deleted and listed, every completed request with method, path, status code and duration |
| WARNING | Assignment not found, invalid request data, update without fields |
| ERROR | Unexpected server errors, failed health check |

Logs contain identifiers and field names only. Assignment titles and descriptions are never logged.

### Log Collection with Loki

`docker compose up --build` also starts Loki, which stores the logs, and Alloy, which reads them from Docker and sends them to Loki.

| File | Purpose |
|------|---------|
| `logging/loki/loki.yml` | Log storage and 7-day retention |
| `logging/alloy/config.alloy` | Reads containers labelled `esof401.logs=true` and turns `level` into a Loki label |
| `monitoring/grafana/dashboards/application-logs.json` | Dashboard with a level filter and a search box |

Open http://localhost:3000/d/application-logs, choose a **Log level** and type a **Search text**, for example `not found`.

![Log search in Loki](docs/screenshots/10-loki-error-filter.png)

Example queries:

```logql
{job="assignment-tracker", level="WARNING"}
{job="assignment-tracker"} |= "Assignment not found"
sum by (level) (count_over_time({job="assignment-tracker"}[5m]))
```

Alloy needs read access to the Docker socket to find the application container. Loki is only reachable inside the Compose network.

## Monitoring

The application exposes metrics in Prometheus format at `GET /metrics`.

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `http_requests_total` | Counter | `method`, `path`, `status_code` | Number of handled HTTP requests |
| `http_request_duration_seconds` | Histogram | `method`, `path` | Request processing time |
| `http_request_errors_total` | Counter | `method`, `path`, `status_code` | Responses with a 4xx or 5xx status code |

The `path` label uses the route template, for example `/assignments/{assignment_id}`, to keep the number of time series small. Requests to `/metrics` are not counted.

`docker compose up --build` also starts Prometheus, configured in `monitoring/prometheus/prometheus.yml` to scrape `app:8000/metrics` every 15 seconds.

| Service | URL |
|---------|-----|
| Grafana dashboard | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Scrape targets | http://localhost:9090/targets |

Example queries:

```promql
sum by (method, path, status_code) (http_requests_total)
sum(rate(http_requests_total[5m]))
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))
sum by (status_code) (http_request_errors_total)
```

### Grafana Dashboard

Grafana creates its data sources and the **University Assignment Tracker** and **Application Logs** dashboards at startup from the files in `monitoring/grafana`. No manual setup is needed, and the dashboards can be viewed without logging in. Port 3000 is only reachable from the local machine.

| Panel | Shows |
|-------|-------|
| Application Status | Whether Prometheus can reach the application |
| Total HTTP Requests | All requests handled since the application started |
| Average Response Duration | Mean processing time since the application started |
| Total HTTP Errors | All 4xx and 5xx responses since the application started |
| HTTP Request Count by Endpoint | Request count over time per method and path |
| HTTP Response Duration | Average and 95th percentile over time |
| HTTP Errors by Status Code | Error count over time per status code |

Counters are kept in memory, so they restart from zero when the application container restarts. Prometheus keeps the history for 7 days.

The panels need traffic to show data. Send a few requests from http://localhost:8000/docs and wait about 15 seconds.

## Continuous Integration

The workflow in `.github/workflows/ci.yml` runs on every push to `main` and on every pull request targeting `main`. It has three jobs that run in order; a failure stops the jobs after it.

| Job | Steps |
|-----|-------|
| Build | Set up Python 3.13, install `requirements.txt`, compile the sources and import the application |
| Test | Install `requirements-dev.txt` and run `pytest -v` |
| Package | Build the Docker image, start a container, wait until its health check reports `healthy`, call `/health`, then remove the container |

Run history: https://github.com/wiam2004/esof401-deployment-maintenance/actions
