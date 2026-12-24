
import time

from gateway.cache import ResponseCache


def test_cache_stores_and_retrieves_response():
    cache = ResponseCache()
    request = {"model": "test-model", "temperature": 0}
    response = {"answer": "Hello"}

    cache.set(request, response)

    assert cache.get(request) == response


def test_cache_ignores_nonzero_temperature():
    cache = ResponseCache()
    request = {"model": "test-model", "temperature": 0.7}
    response = {"answer": "Hello"}

    cache.set(request, response)

    assert cache.get(request) is None


def test_cache_expires_entries(monkeypatch):
    cache = ResponseCache(ttl=10)
    request = {"model": "test-model", "temperature": 0}
    response = {"answer": "Hello"}

    current_time = [1000]
    monkeypatch.setattr(time, "time", lambda: current_time[0])

    cache.set(request, response)
    assert cache.get(request) == response

    current_time[0] = 1011

    assert cache.get(request) is None


def test_cache_respects_maximum_size():
    cache = ResponseCache(max_size=2)

    for number in range(3):
        request = {
            "model": f"model-{number}",
            "temperature": 0
        }
        cache.set(request, {"answer": str(number)})

    assert len(cache.store) == 2
