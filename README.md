# InferScale

A smart gateway that distributes AI requests across multiple workers, supports streaming, handles worker failures, applies backpressure, and measures system performance.

## Project Overview

InferScale is a Python-based gateway built using FastAPI. It distributes incoming AI chat-completion requests across three mock workers using configurable routing policies.

The project demonstrates load balancing, streaming responses, worker health monitoring, retry handling, caching, backpressure, and performance measurement.

## Architecture

The system consists of:

- **Gateway:** Receives requests, authenticates clients, selects workers, and streams responses.
- **Three mock workers:** Simulate AI workers and generate streaming responses.
- **Worker pool:** Tracks worker health and active requests.
- **Scheduler:** Supports round-robin and least-connections routing.
- **Cache:** Stores eligible responses for repeated requests.
- **Monitoring:** Exposes Prometheus metrics and records request logs.

See [Architecture Diagram](docs/architecture.md).

## Technologies Used

- Python 3.11
- FastAPI and Uvicorn
- HTTPX
- PyYAML
- Prometheus Client
- Locust
- Pytest
- Docker and Docker Compose
- Git and GitHub

## Features

- OpenAI-style API endpoints
- Streaming responses
- Three mock workers
- Periodic worker health checks
- Round-robin routing
- Least-connections routing
- Backpressure and request queue limits
- Retry before the first token
- Response caching for temperature 0
- Prometheus metrics
- JSON-lines request logging
- Docker-based deployment
- Routing explanation response headers

## Running the Project

### Prerequisites

- Docker Desktop
- Git

### Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd inferscale
```

### Start the services

```bash
docker compose up --build
```

The services are available at:

| Service | URL |
|---|---|
| Gateway | http://localhost:8000 |
| Worker 1 | http://localhost:8001 |
| Worker 2 | http://localhost:8002 |
| Worker 3 | http://localhost:8003 |
| Prometheus metrics | http://localhost:8000/metrics |

## API Example

Send a streaming chat-completion request:

```bash
curl -N -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-secret-key" \
  -d '{"model":"test-model","messages":[{"role":"user","content":"Explain load balancing"}],"temperature":0.7,"stream":true}'
```

The gateway streams the response as tokens arrive.

## Configuration

The gateway uses environment variables for configuration:

- `INFER_SCALE_API_KEY`: API authentication key.
- `POLICY`: Routing policy (`round_robin` or `least_connections`).
- `CACHE_ENABLED`: Enables or disables response caching.

Worker configuration is stored in `config/workers.yaml`.

The `dev-secret-key` shown in the example is the local development key configured in Docker Compose. It should not be used as a production secret.

## Testing

Run unit tests inside the gateway container:

```bash
docker compose exec gateway python -m pytest /app/tests/unit -v
```

Run integration tests:

```bash
docker compose exec gateway python -m pytest /app/tests/integration -v
```

## Experiments

Three experiments were conducted:

1. **Routing policy comparison:** Compared round-robin and least-connections under different user loads.
2. **Cache comparison:** Compared cache-enabled and cache-disabled performance.
3. **Worker failure:** Observed worker health monitoring and routing during a worker failure simulation.

Benchmark results, charts, and methodology are stored in `benchmarks/final/`.

## Innovation

InferScale includes **Routing Explanation Headers**.

Along with `X-Routed-To`, the gateway returns `X-Route-Reason` to explain why a worker was selected.

- Round-robin: `next worker in rotation`
- Least-connections: `lowest active connections`

See [Innovation Documentation](docs/innovation.md).

## Project Documentation

- [Architecture](docs/architecture.md)
- [Weekly Progress Log](docs/weekly-log.md)
- [Innovation](docs/innovation.md)
- [Final Project Report](docs/report.md)
- [Experiment Summary](benchmarks/final/experiment_summary.csv)
- [Experiment Methodology](benchmarks/final/experiment_methodology.md)

## Important Note

This project uses mock workers to simulate AI-serving behaviour. Its benchmark results demonstrate gateway behaviour and do not represent the performance of a real GPU-backed language model.
