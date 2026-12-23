
import os
import uuid
import asyncio
from contextlib import asynccontextmanager
import httpx
from fastapi.responses import StreamingResponse

from fastapi import FastAPI, Request, Header, HTTPException, Depends
from pydantic import BaseModel

from gateway.worker_pool import WorkerPool


worker_pool = WorkerPool()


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
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))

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
    worker = worker_pool.get_next_worker()

    if worker is None:
        raise HTTPException(
            status_code=503,
            detail="No healthy workers available"
        )

    client = httpx.AsyncClient(timeout=None)

    try:
        worker_request = client.build_request(
            "POST",
            f"{worker['url']}/v1/chat/completions",
            json=request.model_dump()
        )

        worker_response = await client.send(
            worker_request,
            stream=True
        )

        if worker_response.status_code != 200:
            await worker_response.aread()
            status_code = worker_response.status_code
            await worker_response.aclose()
            raise HTTPException(
                status_code=status_code,
                detail="Worker returned an error"
            )

        async def stream_response():
            try:
                async for chunk in worker_response.aiter_raw():
                    yield chunk
            finally:
                await worker_response.aclose()
                await client.aclose()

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

    except Exception:
        await client.aclose()
        raise
