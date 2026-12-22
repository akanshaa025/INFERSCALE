
import random
import asyncio
import json

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

app = FastAPI(title="InferScale Mock Worker")

TOKEN_DELAY = 0.02
active_requests = 0
worker_failed = False

@app.get("/health")
async def health_check():
    if worker_failed:
        return {
            "status": "unhealthy",
            "worker": "mock-worker"
        }

    return {
        "status": "healthy",
        "worker": "mock-worker"
    }

@app.get("/metrics")
async def metrics():
    return {
        "worker": "mock-worker",
        "status": "running",
        "active_requests": active_requests
    }


@app.post("/v1/chat/completions")
async def chat(body: dict):
    async def generate_tokens():
        global active_requests
        active_requests += 1

        try:
            max_tokens = body.get("max_tokens", random.randint(10, 40))

            for i in range(max_tokens):
                # More active requests means slower token generation.
                delay = TOKEN_DELAY * (1 + active_requests / 4)
                await asyncio.sleep(delay)

                chunk = {
                    "choices": [
                        {
                            "delta": {
                                "content": f"tok{i} "
                            }
                        }
                    ]
                }

                yield f"data: {json.dumps(chunk)}\n\n"

            yield "data: [DONE]\n\n"

        finally:
            active_requests -= 1


    return StreamingResponse(
        generate_tokens(),
        media_type="text/event-stream"
    )


@app.post("/fail")
async def fail_worker():
    global worker_failed
    worker_failed = True

    return {
        "status": "failure",
        "worker": "mock-worker",
        "message": "Failure simulation activated"
    }
@app.post("/recover")
async def recover_worker():
    global worker_failed
    worker_failed = False

    return {
        "status": "healthy",
        "worker": "mock-worker",
        "message": "Worker recovered successfully"
    }