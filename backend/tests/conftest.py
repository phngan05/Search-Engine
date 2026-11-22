from types import SimpleNamespace

import pytest
from elastic_transport import ApiResponseMeta, HttpHeaders, NodeConfig
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(search_mode="demo", _env_file=None))) as client:
        yield client


class FakeElasticsearch:
    """Stands in for AsyncElasticsearch: records calls, returns canned bodies or raises canned errors."""

    def __init__(self, **results):
        self.results = results
        self.calls = []
        self.closed = False

    async def _respond(self, name, kwargs):
        self.calls.append((name, kwargs))
        result = self.results[name]
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(body=result)

    async def search(self, **kwargs):
        return await self._respond("search", kwargs)

    async def get(self, **kwargs):
        return await self._respond("get", kwargs)

    async def count(self, **kwargs):
        return await self._respond("count", kwargs)

    async def close(self):
        self.closed = True


def make_api_error(error_class, status, body):
    meta = ApiResponseMeta(status=status, http_version="1.1", headers=HttpHeaders(), duration=0.0,
                           node=NodeConfig("http", "localhost", 9200))
    return error_class(message=str(status), meta=meta, body=body)


@pytest.fixture
def fake_es():
    return FakeElasticsearch


@pytest.fixture
def api_error():
    return make_api_error
