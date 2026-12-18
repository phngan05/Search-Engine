"""Unit tests for ElasticSearchService (official client) without a live cluster."""
import asyncio

import pytest
from elasticsearch import ConnectionError as ESConnectionError
from elasticsearch import ConnectionTimeout, NotFoundError

from backend.app.core.config import Settings
from backend.app.services.search import ElasticSearchService, SearchUnavailable, category_entry


def service_with(fake):
    return ElasticSearchService(Settings(_env_file=None), client=fake)


def test_every_cluster_node_is_registered_for_failover():
    settings = Settings(elasticsearch_url="http://es01:9200, http://es02:9200,http://es03:9200", _env_file=None)
    service = ElasticSearchService(settings)
    hosts = sorted(node.config.host for node in service.es.transport.node_pool.all())
    assert hosts == ["es01", "es02", "es03"]
    asyncio.run(service.close())


def test_empty_url_is_rejected():
    with pytest.raises(ValueError):
        ElasticSearchService(Settings(elasticsearch_url=" , ", _env_file=None))


def test_api_key_is_passed_to_elasticsearch_client(monkeypatch):
    calls = {}

    class Client:
        def __init__(self, **kwargs):
            calls.update(kwargs)

    monkeypatch.setattr("backend.app.services.search.AsyncElasticsearch", Client)
    ElasticSearchService(Settings(elasticsearch_api_key="encoded-key", _env_file=None))

    assert calls["api_key"] == "encoded-key"


@pytest.mark.parametrize("error", [ESConnectionError("node down"), ConnectionTimeout("slow node")])
def test_transport_failures_become_search_unavailable(fake_es, error):
    service = service_with(fake_es(search=error))
    with pytest.raises(SearchUnavailable):
        asyncio.run(service.search(q="graph"))


def test_missing_document_is_none_but_missing_index_is_unavailable(fake_es, api_error):
    missing_doc = api_error(NotFoundError, 404, {"_id": "hep-th/9901001", "found": False})
    fake = fake_es(get=missing_doc)
    assert asyncio.run(service_with(fake).paper("hep-th/9901001")) is None
    # The raw ID is handed to the client, which URL-encodes the slash itself.
    assert fake.calls[0][1]["id"] == "hep-th/9901001"

    missing_index = api_error(NotFoundError, 404, {"error": {"type": "index_not_found_exception"}})
    with pytest.raises(SearchUnavailable):
        asyncio.run(service_with(fake_es(get=missing_index)).paper("x"))


def test_search_maps_hits_and_renames_from(fake_es):
    fake = fake_es(search={"took": 7, "hits": {"total": {"value": 42}, "hits": [
        {"_source": {"id": "a", "title": "T"}, "_score": 1.5, "highlight": {"title": ["<em>T</em>"]}}]}})
    result = asyncio.run(service_with(fake).search(q="t", page=3, size=10))
    assert result == {"total": 42, "engine_took_ms": 7, "items": [
        {"id": "a", "title": "T", "score": 1.5, "highlights": {"title": ["<em>T</em>"]}}]}
    kwargs = fake.calls[0][1]
    assert kwargs["from_"] == 20 and "from" not in kwargs and kwargs["index"] == "papers-v1"


def test_category_entry_restores_code_case_and_dataset_name():
    def bucket(key, codes, category):
        return {"key": key, "doc_count": 5, "sample": {"hits": {"hits": [
            {"_source": {"category_code": codes, "category": category}}]}}}
    assert category_entry(bucket("cs.ro", ["cs.RO"], "Robotics")) == {"code": "cs.RO", "name": "Robotics", "count": 5}
    # Known codes use CATEGORY_NAMES; multi-category papers never leak a joined name.
    assert category_entry(bucket("cs.lg", ["cs.LG", "stat.ML"], "Machine Learning · Statistical Machine Learning"))["name"] == "Machine Learning"
    assert category_entry(bucket("math.ca", ["math.CA", "cs.XX"], "joined"))["name"] == "math.CA"
    assert category_entry({"key": "cs.zz", "doc_count": 1}) == {"code": "cs.zz", "name": "cs.zz", "count": 1}


def test_suggestions_deduplicate_and_respect_limit(fake_es):
    titles = ["A", "A", "B", "C", "D"]
    fake = fake_es(search={"hits": {"hits": [{"_source": {"title": t}} for t in titles]}})
    assert asyncio.run(service_with(fake).suggestions("a", 3)) == ["A", "B", "C"]
    assert fake.calls[0][1]["size"] == 6
