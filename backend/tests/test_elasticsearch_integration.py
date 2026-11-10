"""Run only against a supplied Elasticsearch instance; disposable index is deleted in teardown."""
import os
import uuid
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from data_pipeline.src.index import ingest


@pytest.mark.integration
def test_live_engine(tmp_path):
    url = os.getenv("TEST_ELASTICSEARCH_URL")
    if not url:
        pytest.skip("Set TEST_ELASTICSEARCH_URL to run live Elasticsearch integration")
    index = "paper-atlas-test-" + uuid.uuid4().hex[:12]
    fixture = tmp_path / "papers.jsonl"
    fixture.write_bytes(Path("data/sample.jsonl").read_bytes())
    try:
        stats = ingest(fixture, url, index, batch_size=7)
        assert stats["failed"] == 0 and stats["index_count"] == 30
        settings = Settings(elasticsearch_url=url, elasticsearch_index=index, _env_file=None)
        with TestClient(create_app(settings)) as client:
            result = client.get("/search?q=neural%20retrieval&category_code=cs.IR").json()
            assert result["total"] >= 3 and result["mode"] == "elasticsearch"
            assert result["items"][0]["highlights"]
            assert client.get("/suggestions?q=neural").json()["items"]
            assert client.get("/categories").json()["total_papers"] == 30
            assert client.get("/papers/demo-001").status_code == 200
            assert client.get("/papers/missing").status_code == 404
            assert client.get("/search?q=retreival&fuzzy=true").json()["total"] > 0
            assert client.get("/search?max_words=0").json()["total"] == 0
        with httpx.Client(base_url=url) as es:
            analysis = es.post(f"/{index}/_analyze", json={"analyzer": "scientific_english", "text": "the researchers learning"}).json()
            terms = [t["token"] for t in analysis["tokens"]]
            assert "the" not in terms and "learn" in terms
    finally:
        httpx.delete(f"{url}/{index}", timeout=30).raise_for_status()
