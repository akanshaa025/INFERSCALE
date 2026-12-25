
import os
import uuid
import asyncio
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Header, HTTPException, Depends
from fastapi.responses import StreamingResponse, Response
from starlette.background import BackgroundTask
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel

from gateway.worker_pool import WorkerPool
from gateway.scheduler import Scheduler
from gateway.cache import ResponseCache
from gateway import metrics
from gateway.request_logger import write_request_log


worker_pool = WorkerPool()
scheduler = Scheduler(worker_pool)
response_cache = ResponseCache()


@asynccontextmanager
async def lifespan(app: FastAPI):
    health_task = asyncio.create_task(
        worker_pool.health_check_loop()
    )

    yield

    health_task.cancel()

    try:
        await health_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="InferScale Gateway",
    lifespan=lifespan
)

API_KEY = os.getenv("INFER_SCALE_API_KEY", "dev-secret-key")
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() == "true"
POLICY = os.getenv("POLICY", "round_robin").lower()

ROUTE_REASONS = {
    "round_robin": "next worker in rotation",
    "least_connections": "lowest active connections"
}


class ChatRequest(BaseModel):
    model: str
    messages: list[dict]
    stream: bool = True
    temperature: float = 1.0
    max_tokens: int = 32


async def verify_api_key(x_api_key: str = Header(default=None)):
    if x_api_key != API_KEY:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key"
        )


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get(
        "X-Request-ID",
        str(uuid.uuid4())
    )

    request.state.request_id = request_id

    response = await call_next(request)

    metrics.REQUEST_COUNT.labels(
        status=str(response.status_code)
    ).inc()

    response.headers["X-Request-ID"] = request_id

    return response


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "inferscale-gateway"
    }


@app.get("/metrics")
async def prometheus_metrics():
    return Response(
        generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


@app.get("/v1/models")
async def list_models():
    return {
        "object": "list",
        "data": [
            {
                "id": "inferscale-mock-model",
                "object": "model",
                "owned_by": "inferscale"
            }
        ]
    }


@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatRequest,
    http_request: Request,
    api_key: str = Depends(verify_api_key)
):
    worker = None
    client = None
    worker_response = None
    token_iterator = None
    first_chunk = None

    request_start_time = time.perf_counter()
    request_id = http_request.state.request_id

    queue_wait = 0.0
    ttft = None
    retries = 0

    request_body = request.model_dump()

    # Check the cache only when caching is enabled.
    cached_response = None

    if CACHE_ENABLED:
        cached_response = response_cache.get(request_body)

    if cached_response is not None:
        metrics.CACHE_RESULTS.labels(result="hit").inc()

        def log_cache_hit():
            write_request_log(
                request_id=request_id,
                worker=None,
                status=200,
                queue_wait=0.0,
                ttft=None,
                latency=time.perf_counter() - request_start_time,
                cache_result="HIT",
                retries=0
            )

        async def cached_stream():
            yield cached_response

        return StreamingResponse(
            cached_stream(),
            media_type="text/event-stream",
            headers={
                "X-Cache": "HIT"
            },
            background=BackgroundTask(log_cache_hit)
        )

    metrics.CACHE_RESULTS.labels(result="miss").inc()

    # Original attempt + one retry.
    for attempt in range(2):
        worker = None
        client = None
        worker_response = None

        try:
            # Acquire a worker.
            try:
                worker, queue_wait = await scheduler.acquire()

                metrics.QUEUE_WAIT.observe(queue_wait)

            except TimeoutError:
                raise HTTPException(
                    status_code=503,
                    detail="Worker capacity timeout",
                    headers={"Retry-After": "5"}
                )

            except RuntimeError:
                raise HTTPException(
                    status_code=503,
                    detail="Request queue is full",
                    headers={"Retry-After": "5"}
                )

            # Configure finite timeouts.
            client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    connect=5.0,
                    read=10.0,
                    write=5.0,
                    pool=5.0
                )
            )

            worker_request = client.build_request(
                "POST",
                f"{worker['url']}/v1/chat/completions",
                json=request_body
            )

            worker_response = await client.send(
                worker_request,
                stream=True
            )

            # Retry once if the worker returns a 5xx response.
            if worker_response.status_code >= 500:
                await worker_response.aclose()
                await client.aclose()
                await scheduler.release(worker)

                worker["healthy"] = False
                worker = None
                client = None

                if attempt == 0:
                    retries += 1
                    metrics.RETRY_COUNT.inc()
                    continue

                raise HTTPException(
                    status_code=502,
                    detail="Worker failed after retry"
                )

            # Other non-success responses are not retried.
            if worker_response.status_code != 200:
                status_code = worker_response.status_code

                await worker_response.aread()
                await worker_response.aclose()
                await client.aclose()
                await scheduler.release(worker)

                worker = None
                client = None

                raise HTTPException(
                    status_code=status_code,
                    detail="Worker returned an error"
                )

            # Read the first chunk before returning the response.
            # This allows retry if the stream fails before its first token.
            token_iterator = worker_response.aiter_raw()

            try:
                first_chunk = await token_iterator.__anext__()

                if first_chunk:
                    ttft = time.perf_counter() - request_start_time
                    metrics.TIME_TO_FIRST_TOKEN.observe(ttft)

            except StopAsyncIteration:
                first_chunk = b""

            break

        except (httpx.TimeoutException, httpx.RequestError):
            if worker_response is not None:
                await worker_response.aclose()

            if client is not None:
                await client.aclose()

            if worker is not None:
                await scheduler.release(worker)
                worker["healthy"] = False
                worker = None

            if attempt == 0:
                retries += 1
                metrics.RETRY_COUNT.inc()
                continue

            raise HTTPException(
                status_code=502,
                detail="Worker connection failed after retry"
            )

        except Exception:
            if worker_response is not None:
                await worker_response.aclose()

            if client is not None:
                await client.aclose()

            if worker is not None:
                await scheduler.release(worker)

            raise

    else:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to a worker"
        )

    selected_worker = worker["name"]

    route_reason = ROUTE_REASONS.get(
        POLICY,
        "selected by configured routing policy"
    )

    # Forward the response while collecting chunks for caching.
    async def stream_response():
        response_chunks = []

        try:
            if first_chunk:
                response_chunks.append(first_chunk)
                yield first_chunk

            # No retry is allowed after streaming begins.
            async for chunk in token_iterator:
                response_chunks.append(chunk)
                yield chunk

            # Cache only when caching is enabled and temperature is zero.
            if (
                CACHE_ENABLED
                and response_chunks
                and request_body.get("temperature") == 0
            ):
                response_cache.set(
                    request_body,
                    b"".join(response_chunks)
                )

        finally:
            metrics.REQUEST_LATENCY.observe(
                time.perf_counter() - request_start_time
            )

            await worker_response.aclose()
            await client.aclose()
            await scheduler.release(worker)

    def log_completed_request():
        write_request_log(
            request_id=request_id,
            worker=selected_worker,
            status=200,
            queue_wait=queue_wait,
            ttft=ttft,
            latency=time.perf_counter() - request_start_time,
            cache_result="MISS",
            retries=retries
        )

    return StreamingResponse(
        stream_response(),
        media_type=worker_response.headers.get(
            "content-type",
            "text/event-stream"
        ),
        headers={
            "X-Routed-To": selected_worker,
            "X-Route-Reason": route_reason,
            "X-Cache": "MISS"
        },
        background=BackgroundTask(log_completed_request)
    )
