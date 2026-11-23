import pytest
from elasticsearch import ConnectionTimeout
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.services.search import ElasticSearchService


def test_full_search_flow(client):
    categories = client.get("/categories").json()
    assert categories["total_papers"] == 30
    assert sum(c["count"] for c in categories["items"]) == 30
    response = client.get("/search", params={"q": "neural retrieval", "category_code": "cs.IR", "size": 2})
    assert response.status_code == 200
    result = response.json()
    assert result["mode"] == "demo" and result["total"] >= 3
    assert len(result["items"]) == 2
    first = result["items"][0]
    assert "<em>" in first["highlights"]["title"][0]
    paper = client.get(f"/papers/{first['id']}").json()
    assert paper["title"] == first["title"]
    assert "score" not in paper
    assert client.get("/papers/does-not-exist").status_code == 404
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/docs").status_code == 200


def test_filters_sort_pagination_and_empty(client):
    params = [("category_code", "cs.IR"), ("category_code", "quant-ph"), ("date_from", "2023-01-01"), ("min_words", 0), ("max_words", 100), ("sort", "newest")]
    items = client.get("/search", params=params).json()["items"]
    assert items
    assert all(set(p["category_code"]) & {"cs.IR", "quant-ph"} and p["published_date"] >= "2023-01-01" for p in items)
    assert [p["published_date"] for p in items] == sorted([p["published_date"] for p in items], reverse=True)
    one = client.get("/search?size=5&page=1").json()
    two = client.get("/search?size=5&page=2").json()
    assert not {p["id"] for p in one["items"]}.intersection(p["id"] for p in two["items"])
    assert client.get("/search?q=unfindablexyz").json()["items"] == []
    assert client.get("/search?max_words=0").json()["total"] == 0


def test_suggestions_and_fuzzy(client):
    response = client.get("/suggestions?q=neural%20retr&limit=3")
    assert 0 < len(response.json()["items"]) <= 3
    assert client.get("/suggestions?q=").json() == {"items": []}
    assert client.get("/search?q=retreival&fuzzy=true").json()["total"] > 0
    assert client.get("/search?q=retreival").json()["total"] == 0


@pytest.mark.parametrize("query", ["page=0", "size=101", "min_words=-1", "min_words=100&max_words=2", "date_from=2025-01-01&date_to=2024-01-01", "date_from=bad", "sort=bad", "page=1001&size=10", "fuzzy=bad"])
def test_invalid_search(client, query):
    response = client.get(f"/search?{query}")
    assert response.status_code == 422
    assert "message" in response.json()["error"]


def test_es_timeout_is_structured_503(fake_es):
    settings = Settings(_env_file=None)
    fake = fake_es(search=ConnectionTimeout("sensitive upstream details"), count=ConnectionTimeout("sensitive"))
    service = ElasticSearchService(settings, client=fake)
    with TestClient(create_app(settings, service)) as client:
        for path in ("/search?q=test", "/categories", "/suggestions?q=te", "/health"):
            response = client.get(path)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "search_unavailable"
            assert "sensitive" not in response.text
    assert fake.closed


def test_legacy_arxiv_id_reaches_repository():
    class LegacyService:
        async def paper(self, paper_id):
            assert paper_id == "hep-th/9901001"
            return None
        async def close(self):
            pass
    with TestClient(create_app(Settings(_env_file=None), LegacyService())) as client:
        assert client.get("/papers/hep-th/9901001").status_code == 404


def test_cors(client):
    assert client.get("/categories", headers={"Origin": "http://localhost:3000"}).headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in client.get("/categories", headers={"Origin": "https://unknown.example"}).headers
