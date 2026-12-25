# InferScale — Final Project Report

## 1. Project Overview

InferScale is a smart gateway designed to distribute incoming AI requests across multiple mock workers.

The gateway is developed using Python and FastAPI. It receives chat-completion requests, selects an appropriate worker, and streams the response back to the client.

The project demonstrates important concepts used in distributed AI-serving systems, including load balancing, worker health monitoring, streaming, backpressure, retry handling, caching, and performance monitoring.

The system consists of one gateway and three mock workers.

## 2. Objectives

The main objectives of InferScale were:

- Build an OpenAI-style API gateway.
- Distribute incoming requests across multiple workers.
- Support streaming responses.
- Monitor worker health and automatically exclude unhealthy workers.
- Implement round-robin and least-connections routing policies.
- Handle high request loads using backpressure.
- Retry eligible failed requests.
- Cache responses for eligible requests.
- Monitor system performance using Prometheus metrics.
- Record request information in JSON-lines logs.
- Evaluate the system through integration tests and performance experiments.

## 3. Technologies Used

- **Python 3.11:** Main programming language.
- **FastAPI:** Gateway and mock-worker APIs.
- **Uvicorn:** ASGI server.
- **HTTPX:** Communication between the gateway and workers.
- **PyYAML:** Worker configuration.
- **Prometheus Client:** Performance metrics.
- **Locust:** Load testing.
- **Pytest:** Automated testing.
- **Docker and Docker Compose:** Containerisation and service orchestration.
- **Git and GitHub:** Version control and project hosting.

## 4. System Architecture

InferScale contains the following components:

**Gateway:** Receives incoming API requests, authenticates clients, selects workers, and streams responses.

**Mock Workers:** Three independent workers simulate AI-serving behaviour and generate streaming responses.

**Worker Pool:** Maintains the list of workers and monitors their health.

**Scheduler:** Selects workers using the configured routing policy.

**Backpressure Manager:** Controls access to worker capacity and handles requests waiting for available workers.

**Retry Mechanism:** Retries eligible requests when a worker fails before sending the first token.

**Cache:** Stores eligible responses and replays them for repeated requests.

**Monitoring and Logging:** Collects Prometheus metrics and records request information in JSON-lines format.

The detailed architecture diagram is available in `docs/architecture.md`.

## 5. Implemented Features

The following features were implemented:

1. OpenAI-style API endpoints, including `/v1/chat/completions`, `/v1/models`, and `/health`.
2. API-key authentication using an environment variable.
3. Streaming responses from workers to clients.
4. Three independently running mock workers.
5. Worker health checks performed periodically.
6. Automatic worker exclusion after consecutive health-check failures and rejoining after recovery.
7. Round-robin routing.
8. Least-connections routing.
9. Backpressure with worker capacity limits and a bounded waiting queue.
10. Retry handling for eligible connection errors, timeouts, and server errors before the first token.
11. Response caching for requests with temperature equal to zero.
12. Prometheus metrics for requests, latency, TTFT, queue waiting time, worker health, active requests, cache results, and retries.
13. JSON-lines request logging.
14. Docker Compose deployment.
15. Routing explanation response headers.

## 6. Testing and Validation

Unit tests were written for the routing policies, worker scheduling, and caching functionality.

The completed unit-test suite reported **8 passing tests**.

An integration test was also created to verify that a chat-completion request could pass through the gateway, reach a worker, and return a streaming response.

Additional manual tests were conducted to verify:

- API-key authentication.
- Gateway health.
- Worker health and recovery.
- Worker selection and routing.
- Streaming responses.
- Backpressure and queue timeouts.
- Retry behaviour.
- Cache hits and misses.
- Prometheus metrics.
- Request logging.

The services were run using Docker Compose.

## 7. Performance Experiments

Three experiments were conducted using Locust, with three mock workers.

### Experiment 1: Round-Robin vs Least-Connections

**Objective:** Compare the performance of the two routing policies under different request loads.

**Configuration:**
- Three workers.
- W-mixed workload consisting of approximately 80% short prompts and 20% long prompts.
- Cache disabled.
- 16 and 64 concurrent users.
- Three runs for each condition.

**Results:**

| Policy | Users | Median P50 TTFT | Median P95 TTFT | Median Throughput |
|---|---:|---:|---:|---:|
| Round-robin | 16 | 48 ms | 65 ms | 5.04 req/s |
| Least-connections | 16 | 44 ms | 59 ms | 5.07 req/s |
| Round-robin | 64 | 9900 ms | 10000 ms | 1.20 req/s |
| Least-connections | 64 | 620 ms | 980 ms | 11.02 req/s |

At 16 users, both policies performed similarly, with least-connections showing slightly lower median latency.

At 64 users, the workload exceeded the combined worker capacity. The results showed substantial variability and request failures in some runs. These results are treated as overload observations rather than a clean steady-state comparison.

The detailed results are available in `benchmarks/final/experiment_summary.csv` and `benchmarks/final/experiment1_p95_comparison.png`.

### Experiment 2: Cache Enabled vs Cache Disabled

**Objective:** Evaluate the effect of response caching on request latency and throughput.

**Configuration:**
- Three workers.
- W-repeat workload.
- 32 concurrent users.
- Temperature set to zero.
- Approximately 30% repeated prompts.
- Three runs for each condition.
- Least-connections routing.

**Results:**

| Condition | Median P50 TTFT | Median P95 TTFT | Median Throughput |
|---|---:|---:|---:|
| Cache OFF | 56 ms | 72 ms | 9.08 req/s |
| Cache ON | 46 ms | 64 ms | 10.73 req/s |

The median cache hit rate across the three cache-enabled runs was approximately 30.8%.

The results indicate that caching reduced response latency and improved throughput for the repeated-prompt workload.

The detailed results are available in `benchmarks/final/experiment_summary.csv` and `benchmarks/final/experiment2_cache_comparison.png`.

### Experiment 3: Worker Failure

**Objective:** Observe how the gateway behaves when a worker becomes unhealthy during request processing.

**Configuration:**
- Three workers.
- W-mixed workload.
- 21 concurrent users.
- Worker 1 was made unhealthy using the `/fail` endpoint during the benchmark.
- Worker health metrics and request logs were examined.

**Results:**

| Metric | Result |
|---|---:|
| Median P50 TTFT | 56 ms |
| Median P95 TTFT | 76 ms |
| Median Throughput | 5.97 req/s |
| Locust request failures | 0 |

The worker health metrics confirmed that worker 1 became unhealthy while workers 2 and 3 remained healthy. Subsequent request logs showed requests being routed to workers 2 and 3.

A separate Docker container stop/start check was also performed to examine worker exclusion and recovery.

No request failures were recorded in the corrected Locust benchmark.

The detailed results are available in `benchmarks/final/experiment_summary.csv` and `benchmarks/final/experiment3_worker_failure.png`.

## 8. Innovation: Routing Explanation Headers

The implemented innovation focuses on making worker-routing decisions more transparent.

The gateway already returned an `X-Routed-To` response header identifying the selected worker. However, this did not explain why that worker was selected.

To improve transparency, the `X-Route-Reason` response header was added to successful worker-routed streaming responses.

The header provides the following explanations:

- **Round-robin:** `next worker in rotation`
- **Least-connections:** `lowest active connections`

Both routing policies were tested, and the expected explanations were returned.

This feature helps API users understand the gateway's routing decisions without inspecting internal logs.

More details are available in `docs/innovation.md`.

## 9. Challenges and Limitations

During development, several challenges were encountered, including Docker configuration, environment-variable settings, worker health-check behaviour, test execution, and performance-test corrections.

The following limitations should be considered when interpreting the results:

- The experiments did not include a separate 20-second warm-up period before measurement.
- The 64-user routing experiment exceeded the combined worker capacity and produced highly variable results.
- The measured worker-failure experiment used the `/fail` health simulation rather than killing a worker container during the benchmark.
- The separate container stop/start test was conducted outside the measured benchmark.
- Exact worker failure-detection and recovery times were not recorded.
- The workers are mock services and do not represent real GPU-backed language models.
- Request logging does not currently record every error that occurs before streaming begins.

These limitations are documented to ensure that the experimental results are interpreted accurately.

## 10. Learning Outcomes

Through this project, I gained practical experience with:

- Designing and developing APIs using FastAPI.
- Understanding distributed request routing and load balancing.
- Implementing streaming responses.
- Managing worker health and availability.
- Handling request concurrency and backpressure.
- Implementing retry mechanisms and caching.
- Collecting performance metrics using Prometheus.
- Conducting load tests using Locust.
- Writing unit and integration tests.
- Running multiple services using Docker Compose.
- Analysing experimental results and identifying system limitations.

## 11. Conclusion

InferScale successfully demonstrates how a gateway can distribute incoming AI requests across multiple workers while supporting streaming, worker health monitoring, configurable routing, backpressure, retry handling, caching, and performance monitoring.

The three experiments provided insights into routing-policy behaviour, the benefits of caching, and the gateway's response to worker failure.

The routing explanation headers further improve the transparency of worker selection.

Overall, the project provided practical experience in building and evaluating a distributed AI-serving gateway using modern Python development and deployment tools.
