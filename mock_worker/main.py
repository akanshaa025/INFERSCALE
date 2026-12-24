
import random
import asyncio
import json

from fastapi import FastAPI
from fastapi.responses import StreamingResponse, JSONResponse

app = FastAPI(title="InferScale Mock Worker")

TOKEN_DELAY = 0.02
active_requests = 0
worker_failed = False
fail_next_request = False
fail_after_first_token = False
delay_first_token = False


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
    global fail_next_request

    # Simulate one server error before streaming starts.
    if fail_next_request:
        fail_next_request = False

        return JSONResponse(
            status_code=500,
            content={
                "error": "Simulated worker failure"
            }
        )

    async def generate_tokens():
        global active_requests, fail_after_first_token
        global delay_first_token

        active_requests += 1

        try:
            max_tokens = body.get(
                "max_tokens",
                random.randint(10, 40)
            )

            for i in range(max_tokens):

                # Delay the first token to simulate a timeout.
                if i == 0 and delay_first_token:
                    delay_first_token = False
                    await asyncio.sleep(12)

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

                # Simulate failure after the first token.
                if i == 0 and fail_after_first_token:
                    fail_after_first_token = False
                    raise RuntimeError(
                        "Simulated failure after first token"
                    )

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


@app.post("/fail-next")
async def fail_next():
    global fail_next_request
    fail_next_request = True

    return {
        "status": "success",
        "message": "Next chat request will return HTTP 500"
    }


@app.post("/fail-after-first-token")
async def fail_after_first():
    global fail_after_first_token
    fail_after_first_token = True

    return {
        "status": "success",
        "message": "Next chat stream will fail after its first token"
    }


@app.post("/delay-first-token")
async def delay_first():
    global delay_first_token
    delay_first_token = True

    return {
        "status": "success",
        "message": "Next chat stream will delay its first token by 12 seconds"
    }
