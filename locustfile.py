
import json
import random
import time
import uuid
from pathlib import Path

from locust import HttpUser, task, between


PROMPTS_DIR = Path(__file__).parent / "benchmarks" / "prompts"

with open(PROMPTS_DIR / "repeated.txt", encoding="utf-8") as file:
    REPEATED_PROMPT = file.read().strip()

with open(PROMPTS_DIR / "short.txt", encoding="utf-8") as file:
    SHORT_PROMPT = file.read().strip()

with open(PROMPTS_DIR / "long.txt", encoding="utf-8") as file:
    LONG_PROMPT = file.read().strip()


class InferScaleUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def send_chat_request(self):
        is_repeated = random.random() < 0.30

        if is_repeated:
            prompt = REPEATED_PROMPT
        else:
            prompt = random.choice([SHORT_PROMPT, LONG_PROMPT])
            prompt += f"\nRequest reference: {uuid.uuid4()}"

        start_time = time.perf_counter()
        first_chunk_recorded = False

        with self.client.post(
            "/v1/chat/completions",
            headers={"X-API-Key": "dev-secret-key"},
            json={
                "model": "test-model",
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0,
                "max_tokens": 32,
                "stream": True
            },
            stream=True,
            catch_response=True
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"Unexpected status code: {response.status_code}"
                )
                return

            cache_result = response.headers.get("X-Cache", "MISS").upper()

            self.environment.events.request.fire(
                request_type="CACHE",
                name=cache_result,
                response_time=0,
                response_length=0,
                response=response,
                context={},
                exception=None,
                start_time=start_time,
                url=self.host + "/v1/chat/completions"
            )

            for line in response.iter_lines():
                if not line:
                    continue

                if isinstance(line, bytes):
                    line = line.decode("utf-8", errors="replace")

                if not line.startswith("data:"):
                    continue

                data = line[5:].strip()

                if data == "[DONE]":
                    continue

                if not first_chunk_recorded:
                    try:
                        chunk = json.loads(data)
                        choices = chunk.get("choices", [])
                        delta = choices[0].get("delta", {}) if choices else {}
                        text = delta.get("content") or chunk.get("text")
                    except (json.JSONDecodeError, IndexError, AttributeError):
                        text = data

                    if text:
                        ttft_ms = (
                            time.perf_counter() - start_time
                        ) * 1000

                        self.environment.events.request.fire(
                            request_type="STREAM",
                            name="TTFT",
                            response_time=ttft_ms,
                            response_length=len(data),
                            response=response,
                            context={},
                            exception=None,
                            start_time=start_time,
                            url=self.host + "/v1/chat/completions"
                        )

                        first_chunk_recorded = True

            if first_chunk_recorded:
                response.success()
            else:
                response.failure("No text chunk received")
