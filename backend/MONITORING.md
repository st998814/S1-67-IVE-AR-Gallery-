# AR Gallery — Application Monitoring

Lightweight observability for the Flask API using **InfluxDB** (metrics store) and **Grafana** (dashboards / demo alerting).

## Architecture and data flow

```mermaid
flowchart LR
  Client[API clients / demo script] -->|HTTP /api/*| Backend[Flask backend]
  Backend -->|enqueue metric point| Writer[Async metrics writer]
  Writer -->|batch write| Influx[(InfluxDB<br/>bucket: app_monitoring)]
  Grafana[Grafana :3000] -->|Flux queries| Influx
  Backend -.->|business traffic unchanged| Postgres[(PostgreSQL)]
```

1. Each `/api/*` response is observed by monitoring middleware.
2. A metric point (method, normalized endpoint, status, duration, timestamp) is queued.
3. A background writer flushes batches to InfluxDB measurement `http_requests`.
4. Grafana reads that bucket and renders **AR Gallery — Application Monitoring**.

Monitoring is optional: the core stack (`make up`) does not start InfluxDB or Grafana.

## Responsibilities

| Component | Role |
|-----------|------|
| **Flask middleware** (`backend/monitoring/`) | Collect request count, latency, status, method, normalized path |
| **InfluxDB** | Time-series store for application metrics (not business data) |
| **Grafana** | Visualize metrics and host a demonstration alert |

## How metrics are collected

- Hooks run alongside existing request logging; they do **not** replace it.
- Only `/api/*` paths are sampled.
- Endpoint labels prefer Flask route templates (for example `/api/content/<path:content_id>`) to avoid high-cardinality resource IDs.
- Request bodies, headers, credentials, and personal data are never recorded.
- Writer failures are logged and dropped — API responses are not blocked.

### Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `METRICS_ENABLED` | `false` (`true` via monitoring compose) | Enable collection |
| `INFLUXDB_URL` | `http://influxdb:8086` | InfluxDB base URL |
| `INFLUXDB_TOKEN` | `ar-gallery-dev-influx-token` | API token |
| `INFLUXDB_ORG` | `ar-gallery` | Organization |
| `INFLUXDB_BUCKET` | `app_monitoring` | Metrics bucket |
| `INFLUXDB_USERNAME` / `INFLUXDB_PASSWORD` | `admin` / `changeme-influx` | Initial Influx setup |
| `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD` | `admin` / `changeme-grafana` | Grafana login |
| `GRAFANA_PORT` | `3000` | Host port for Grafana |
| `METRICS_FLUSH_INTERVAL_SECONDS` | `2` | Batch flush interval |
| `METRICS_MAX_BATCH_SIZE` | `50` | Max points per flush |

Override these in the repository-root `.env` (never commit secrets).

## Start and stop

From `backend/`:

```bash
# Application + monitoring stack
make monitoring-up

# Stop monitoring-enabled compose project
make monitoring-down

# Core app only (no Grafana / InfluxDB)
make up
make down
```

Equivalent docker compose:

```bash
docker compose --env-file ../.env \
  -f docker-compose.yml \
  -f docker-compose.monitoring.yml \
  up -d --build
```

## Access Grafana

- URL: [http://127.0.0.1:3000](http://127.0.0.1:3000)
- Default login: `admin` / `changeme-grafana` (override with env vars)
- Dashboard: **AR Gallery — Application Monitoring** (folder **AR Gallery**)

InfluxDB is reachable only on the Docker network (`influxdb:8086`), not published to the host.

## Generate demonstration traffic

Safe, read-only endpoints only:

```bash
make demo-traffic
# or
python3 scripts/generate_demo_traffic.py --rounds 20
```

After a few seconds (flush interval), refresh Grafana.

## How to interpret the dashboard

| Panel | Meaning |
|-------|---------|
| **Total API requests** | Count of sampled requests in the selected time range |
| **Request rate** | Approximate requests per second |
| **Average / P95 response time** | Latency distribution for the API |
| **HTTP error rate** | Share of 4xx/5xx responses |
| **Status code distribution** | Breakdown by HTTP status |
| **Response time by endpoint** | Mean latency per normalized route |

Demo alert: **API error rate exceeds 5%** (five-minute window). It surfaces in Grafana Alerting; external notification channels are not wired.

## Known limitations and future improvements

- Proof-of-concept only — single-node Docker, no HA, no auth hardening.
- Demo credentials are defaults for local use; replace before any shared environment.
- Dropped metrics when the queue is full or InfluxDB is down (by design).
- Alert notifications intentionally stop at Grafana UI (webhook placeholder).
- No RED/USE service-level objectives, tracing, or log correlation yet.
- Future: OpenTelemetry export, per-blueprint SLOs, authenticated Grafana, retention policies tuned for production.
