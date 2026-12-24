
import hashlib
import json
import time
from collections import OrderedDict


class ResponseCache:
    def __init__(self, max_size=1000, ttl=3600):
        self.max_size = max_size
        self.ttl = ttl
        self.store = OrderedDict()

    def make_key(self, request_body):
        sorted_body = json.dumps(
            request_body,
            sort_keys=True
        )
        return hashlib.sha256(
            sorted_body.encode("utf-8")
        ).hexdigest()

    def get(self, request_body):
        if request_body.get("temperature") != 0:
            return None

        key = self.make_key(request_body)
        entry = self.store.get(key)

        if entry is None:
            return None

        response, timestamp = entry

        if time.time() - timestamp >= self.ttl:
            del self.store[key]
            return None

        self.store.move_to_end(key)
        return response

    def set(self, request_body, response):
        if request_body.get("temperature") != 0:
            return

        key = self.make_key(request_body)

        self.store[key] = (response, time.time())
        self.store.move_to_end(key)

        while len(self.store) > self.max_size:
            self.store.popitem(last=False)
