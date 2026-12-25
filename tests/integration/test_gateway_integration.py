import httpx


GATEWAY_URL = "http://localhost:8000"
API_KEY = "dev-secret-key"


def test_gateway_streams_response_through_workers():
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            f"{GATEWAY_URL}/v1/chat/completions",
            headers={
                "X-API-Key": API_KEY
            },
            json={
                "model": "test-model",
                "messages": [
                    {
                        "role": "user",
                        "content": "Integration test"
                    }
                ],
                "temperature": 0.7,
                "stream": True
            }
        )

    assert response.status_code == 200

    assert response.headers["X-Routed-To"] in [
        "worker-1",
        "worker-2",
        "worker-3"
    ]

    assert "[DONE]" in response.text