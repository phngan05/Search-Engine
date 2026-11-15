import asyncio

import httpx

from backend.app.core.config import Settings
from backend.app.services.search import ElasticSearchService


class FakeAsyncClient:
    def __init__(self, base_url, timeout, failures, calls):
        self.base_url = base_url
        self.failures = failures
        self.calls = calls

    async def request(self, method, path, **kwargs):
        self.calls.append(self.base_url)
        if self.failures:
            raise self.failures.pop(0)
        request = httpx.Request(method, self.base_url + path)
        return httpx.Response(200, json={"ok": True}, request=request)

    async def aclose(self):
        pass


def test_search_fails_over_and_rotates_nodes(monkeypatch):
    calls = []
    failures = [httpx.ConnectError("node unavailable")]
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda base_url, timeout: FakeAsyncClient(base_url, timeout, failures, calls),
    )
    service = ElasticSearchService(Settings(
        elasticsearch_url="http://es01:9200,http://es02:9200",
        _env_file=None,
    ))

    assert asyncio.run(service.request("GET", "/papers-v1/_count")) == {"ok": True}
    assert asyncio.run(service.request("GET", "/papers-v1/_count")) == {"ok": True}

    assert calls == [
        "http://es01:9200",
        "http://es02:9200",
        "http://es02:9200",
    ]
    asyncio.run(service.close())
