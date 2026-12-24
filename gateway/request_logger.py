
import json
import os
from datetime import datetime, timezone


LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "requests.jsonl")


def write_request_log(
    request_id,
    worker,
    status,
    queue_wait,
    ttft,
    latency,
    cache_result,
    retries
):
    os.makedirs(LOG_DIR, exist_ok=True)

    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "worker": worker,
        "status": status,
        "queue_wait_seconds": queue_wait,
        "ttft_seconds": ttft,
        "latency_seconds": latency,
        "cache_result": cache_result,
        "retries": retries
    }

    with open(LOG_FILE, "a", encoding="utf-8") as log_file:
        log_file.write(
            json.dumps(log_entry) + "\n"
        )
