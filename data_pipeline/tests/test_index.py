import json
from pathlib import Path

import httpx

from data_pipeline.src import index


class FakeClient:
    def __init__(self, base_url, timeout, headers=None):
        self.calls = []
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def response(self, method, path, status=200, payload=None):
        request = httpx.Request(method, f"http://elasticsearch{path}")
        return httpx.Response(status, json=payload, request=request)

    def head(self, path):
        self.calls.append(("HEAD", path))
        return self.response("HEAD", path)

    def delete(self, path):
        self.calls.append(("DELETE", path))
        return self.response("DELETE", path)

    def put(self, path, json):
        self.calls.append(("PUT", path))
        return self.response("PUT", path)

    def post(self, path, content=None, headers=None):
        self.calls.append(("POST", path))
        if path == "/_bulk":
            count = len(content.decode().strip().splitlines()) // 2
            return self.response("POST", path, payload={"items": [{"index": {"status": 201}} for _ in range(count)]})
        return self.response("POST", path)

    def get(self, path):
        self.calls.append(("GET", path))
        return self.response("GET", path, payload={"count": 30})


def test_recreate_replaces_index_and_ingests_fixture(tmp_path, monkeypatch):
    fake_client = FakeClient("http://elasticsearch", timeout=60)
    def fake_http_client(**kwargs):
        fake_client.headers = kwargs.get("headers")
        return fake_client
    monkeypatch.setattr(index.httpx, "Client", fake_http_client)
    fixture = Path(__file__).resolve().parents[2] / "data" / "sample.jsonl"
    input_path = tmp_path / "papers.jsonl"
    input_path.write_bytes(fixture.read_bytes())

    stats = index.ingest(input_path, "http://elasticsearch", "papers-v1", recreate=True, api_key="encoded-key")

    assert fake_client.headers == {"Authorization": "ApiKey encoded-key"}
    assert fake_client.calls[:3] == [
        ("HEAD", "/papers-v1"),
        ("DELETE", "/papers-v1"),
        ("PUT", "/papers-v1"),
    ]
    assert stats["input"] == stats["succeeded"] == stats["index_count"] == 30
