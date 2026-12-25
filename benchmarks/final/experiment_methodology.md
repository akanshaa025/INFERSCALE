# Experiment Methodology

## Common Setup
- Three mock workers were used.
- Load testing was performed using Locust.
- Each experiment used the workload and configuration specified for that experiment.
- Results were collected in CSV format.
- The reported summaries use the median and min-max range across three runs where applicable.

## Experiment 1: Routing Policy Comparison
- Compared round-robin and least-connections.
- Tested at 16 and 64 concurrent users.
- Used the W-mixed workload.
- Cache was disabled.
- The 64-user tests exceeded the combined worker capacity and are treated as overload observations, not a clean steady-state policy comparison.

## Experiment 2: Cache ON vs Cache OFF
- Used 32 concurrent users and the W-repeat workload.
- Compared cache enabled and disabled.
- Used temperature 0 to allow caching.
- The cache-on runs were performed without restarting the gateway, preserving its in-memory cache.

## Experiment 3: Worker Failure
- Used 21 concurrent users and the W-mixed workload.
- Worker 1 was made unhealthy using the `/fail` endpoint during the run.
- Health metrics and request logs were examined to verify worker exclusion.
- A separate container stop/start check was also performed.
- No request failures were recorded in the corrected Locust run.

## Methodology Limitations
- The experiments did not include the prescribed separate 20-second warm-up period. This deviation should be considered when interpreting the results.
- Experiment 3 used the worker's `/fail` health simulation during the benchmark; it was not a container-kill benchmark.
- The separate container stop/start check was performed outside the measured benchmark run.
- The results should be interpreted in light of these limitations.