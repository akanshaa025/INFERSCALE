import random
def round_robin(workers, state):
    """
    Select workers one by one in circular order.
    """
    if not workers:
        raise ValueError("No workers available")

    worker = workers[state["rr"] % len(workers)]
    state["rr"] += 1

    return worker

def least_connections(workers, state=None):
    """
    Select the healthy worker with the fewest active requests.
    Break ties randomly.
    """
    if not workers:
        raise ValueError("No workers available")

    min_connections = min(
        worker["inflight"] for worker in workers
    )

    least_loaded_workers = [
        worker for worker in workers
        if worker["inflight"] == min_connections
    ]

    return random.choice(least_loaded_workers)
def test_unhealthy_workers_are_skipped():
    pool = WorkerPool.__new__(WorkerPool)

    pool.workers = [
        {"name": "worker-1", "healthy": True, "inflight": 3},
        {"name": "worker-2", "healthy": False, "inflight": 0},
        {"name": "worker-3", "healthy": True, "inflight": 1},
    ]

    pool.policy = "least_connections"

    selected = pool.get_next_worker()

    assert selected["name"] == "worker-3"