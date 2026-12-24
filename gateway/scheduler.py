
import asyncio
import time

from gateway.policies import round_robin, least_connections
from gateway import metrics


class Scheduler:
    def __init__(self, worker_pool):
        self.worker_pool = worker_pool
        self.condition = asyncio.Condition()
        self.waiting = 0
        self.max_waiting = 100
        self.wait_timeout = 10

    def _select_available_worker(self):
        available_workers = [
            worker for worker in self.worker_pool.workers
            if worker["healthy"]
            and worker["inflight"] < worker["max_concurrency"]
        ]

        if not available_workers:
            return None

        if self.worker_pool.policy == "least_connections":
            return least_connections(available_workers)

        return round_robin(
            available_workers,
            self.worker_pool.scheduling_state
        )

    def _has_available_worker(self):
        return any(
            worker["healthy"]
            and worker["inflight"] < worker["max_concurrency"]
            for worker in self.worker_pool.workers
        )

    async def acquire(self):
        start_time = time.monotonic()

        async with self.condition:
            worker = self._select_available_worker()

            if worker is not None:
                worker["inflight"] += 1

                metrics.WORKER_INFLIGHT.labels(
                    worker=worker["name"]
                ).set(worker["inflight"])

                return worker, 0.0

            if self.waiting >= self.max_waiting:
                raise RuntimeError("Request queue is full")

            self.waiting += 1

            try:
                await asyncio.wait_for(
                    self.condition.wait_for(
                        self._has_available_worker
                    ),
                    timeout=self.wait_timeout
                )

                worker = self._select_available_worker()
                worker["inflight"] += 1

                metrics.WORKER_INFLIGHT.labels(
                    worker=worker["name"]
                ).set(worker["inflight"])

                queue_wait = time.monotonic() - start_time
                return worker, queue_wait

            finally:
                self.waiting -= 1

    async def release(self, worker):
        async with self.condition:
            worker["inflight"] -= 1

            metrics.WORKER_INFLIGHT.labels(
                worker=worker["name"]
            ).set(worker["inflight"])

            self.condition.notify_all()
