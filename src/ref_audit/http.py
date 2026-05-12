from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ref_audit.cache import FileCache


class JsonHttpClient:
    def __init__(self, cache: FileCache | None = None, timeout: int = 30) -> None:
        self.cache = cache
        self.timeout = timeout

    def get_json(
        self,
        url: str,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        use_cache: bool = True,
    ) -> Any:
        query_url = url
        if params:
            query_url = f"{url}?{urlencode(params)}"

        cache_key = f"GET:{query_url}"
        if use_cache and self.cache:
            cached = self.cache.get_json(cache_key)
            if cached is not None:
                return cached

        request_headers = {"User-Agent": "audit-my-refs/0.1.0", **(headers or {})}
        request = Request(query_url, headers=request_headers, method="GET")
        with urlopen(request, timeout=self.timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))

        if use_cache and self.cache:
            self.cache.set_json(cache_key, payload)
        return payload

    def post_json(
        self,
        url: str,
        body: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> Any:
        request_headers = {
            "Content-Type": "application/json",
            "User-Agent": "audit-my-refs/0.1.0",
            **(headers or {}),
        }
        data = json.dumps(body).encode("utf-8")
        request = Request(url, data=data, headers=request_headers, method="POST")
        with urlopen(request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))
