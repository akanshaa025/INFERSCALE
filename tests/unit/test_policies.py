import pytest

from gateway.policies import round_robin


def test_round_robin_cycles_through_workers():
    workers = [
        {"name": "worker-1"},
        {"name": "worker-2"},
        {"name": "worker-3"},
    ]

    state = {"rr": 0}

    selected = [
        round_robin(workers, state)["name"]
        for _ in range(6)
    ]

    assert selected == [
        "worker-1",
        "worker-2",
        "worker-3",
        "worker-1",
        "worker-2",
        "worker-3",
    ]
from gateway.policies import least_connections


def test_least_connections_selects_worker_with_fewest_requests():
    workers = [
        {"name": "worker-1", "inflight": 5},
        {"name": "worker-2", "inflight": 2},
        {"name": "worker-3", "inflight": 4},
    ]

    selected = least_connections(workers)

    assert selected["name"] == "worker-2"

def test_least_connections_breaks_ties_between_workers():
    workers = [
        {"name": "worker-1", "inflight": 2},
        {"name": "worker-2", "inflight": 2},
        {"name": "worker-3", "inflight": 5},
    ]

    selected = least_connections(workers)

    assert selected["name"] in ["worker-1", "worker-2"]
def test_least_connections_raises_error_when_no_workers_available():
    with pytest.raises(ValueError, match="No workers available"):
        least_connections([])