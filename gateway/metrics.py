
from prometheus_client import Counter, Histogram, Gauge


# Total number of incoming requests.
REQUEST_COUNT = Counter(
    "inferscale_requests_total",
    "Total number of requests received by the gateway",
    ["status"]
)

# Time taken for the first token to arrive.
TIME_TO_FIRST_TOKEN = Histogram(
    "inferscale_ttft_seconds",
    "Time taken to receive the first token",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30)
)

# Total request processing time.
REQUEST_LATENCY = Histogram(
    "inferscale_request_latency_seconds",
    "Total request processing time",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30)
)

# Time spent waiting for an available worker.
QUEUE_WAIT = Histogram(
    "inferscale_queue_wait_seconds",
    "Time spent waiting for worker capacity",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30)
)

# Number of active requests per worker.
WORKER_INFLIGHT = Gauge(
    "inferscale_worker_inflight",
    "Number of active requests per worker",
    ["worker"]
)

# Worker health status: 1 = healthy, 0 = unhealthy.
WORKER_HEALTH = Gauge(
    "inferscale_worker_healthy",
    "Worker health status",
    ["worker"]
)

# Cache hit and miss counts.
CACHE_RESULTS = Counter(
    "inferscale_cache_results_total",
    "Number of cache hits and misses",
    ["result"]
)

# Number of retries performed.
RETRY_COUNT = Counter(
    "inferscale_retries_total",
    "Total number of worker retries"
)
