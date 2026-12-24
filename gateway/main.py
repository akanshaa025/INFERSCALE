
import os
import uuid
import asyncio
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Header, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from gateway.worker_pool import WorkerPool
from gateway.scheduler import Scheduler


worker_pool = WorkerPool()
scheduler = Scheduler(worker_pool)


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


class ChatRequest(BaseModel):
    model: str
    messages: list[dict]
    stream: bool = True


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

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id

    return response


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "inferscale-gateway"
    }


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
    api_key: str = Depends(verify_api_key)
):
    worker = None
    client = None
    worker_response = None
    token_iterator = None
    first_chunk = None

    # Original attempt + one retry.
    for attempt in range(2):
        worker = None
        client = None
        worker_response = None

        try:
            # Acquire a worker, returning HTTP 503 if capacity is unavailable.
            try:
                worker, queue_wait = await scheduler.acquire()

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

            # Finite timeouts allow connection and first-token failures
            # to trigger the retry logic.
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
                json=request.model_dump()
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

    async def stream_response():
        try:
            if first_chunk:
                yield first_chunk

            # No retry is allowed after streaming begins.
            async for chunk in token_iterator:
                yield chunk

        finally:
            await worker_response.aclose()
            await client.aclose()
            await scheduler.release(worker)

    return StreamingResponse(
        stream_response(),
        media_type=worker_response.headers.get(
            "content-type",
            "text/event-stream"
        ),
        headers={
            "X-Routed-To": worker["name"]
        }
    )
