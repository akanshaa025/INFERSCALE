
import asyncio
import httpx
import yaml
import os

from gateway.policies import round_robin, least_connections
from gateway import metrics


class WorkerPool:
    def __init__(self, config_path="config/workers.yaml"):
        with open(config_path, "r") as file:
            config = yaml.safe_load(file)

        self.workers = config["workers"]
        self.current_worker = 0
        self.scheduling_state = {"rr": 0}
        self.policy = os.getenv("POLICY", "round_robin")

        for worker in self.workers:
            worker["healthy"] = True
            worker["failure_count"] = 0
            worker["inflight"] = 0

            # Initialize Prometheus worker metrics.
            metrics.WORKER_HEALTH.labels(
                worker=worker["name"]
            ).set(1)

            metrics.WORKER_INFLIGHT.labels(
                worker=worker["name"]
            ).set(0)

    def get_workers(self):
        return self.workers

    async def check_worker_health(self, worker):
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(
                    f"{worker['url']}/health"
                )

            if response.status_code == 200:
                worker["failure_count"] = 0
                worker["healthy"] = True
            else:
                worker["failure_count"] += 1

        except httpx.RequestError:
            worker["failure_count"] += 1

        if worker["failure_count"] >= 3:
            worker["healthy"] = False

        # Update Prometheus worker health metric.
        metrics.WORKER_HEALTH.labels(
            worker=worker["name"]
        ).set(1 if worker["healthy"] else 0)

        # Update Prometheus in-flight request metric.
        metrics.WORKER_INFLIGHT.labels(
            worker=worker["name"]
        ).set(worker["inflight"])

    async def health_check_loop(self):
        while True:
            for worker in self.workers:
                await self.check_worker_health(worker)

            await asyncio.sleep(2)

    def get_next_worker(self):
        healthy_workers = [
            worker for worker in self.workers
            if worker["healthy"]
        ]

        if self.policy == "least_connections":
            return least_connections(healthy_workers)

        return round_robin(
            healthy_workers,
            self.scheduling_state
        )
