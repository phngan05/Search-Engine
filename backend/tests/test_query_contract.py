import asyncio
from datetime import date

import httpx

from backend.app.core.config import Settings
from backend.app.services.query import build_query
from backend.app.services.search import ElasticSearchService


def test_filters_are_score_independent_and_zero_bounds_are_retained():
    query = build_query(q="neural retrieval", category_code=["cs.IR", "cs.LG"],
                        date_from=date(2024, 1, 1), min_words=0, max_words=50)
    filters = query["query"]["bool"]["filter"]
    assert {"terms": {"category_code": ["cs.IR", "cs.LG"]}} in filters
    assert {"range": {"published_date": {"gte": "2024-01-01"}}} in filters
    assert {"range": {"summary_word_count": {"gte": 0, "lte": 50}}} in filters
    text = query["query"]["bool"]["must"][0]["multi_match"]
    assert text["operator"] == "and" and text["fields"][0] == "title^3"
    assert "fuzziness" not in text
    assert query["highlight"]["encoder"] == "html"


def test_match_mode_fuzzy_and_baseline():
    text = build_query(q="retreival", mode="match", fuzzy=True)["query"]["bool"]["must"][0]["match"]["summary"]
    assert text["fuzziness"] == "AUTO" and text["prefix_length"] == 1
    baseline = build_query(q="retrieval", ranking="baseline")["query"]["bool"]["must"][0]["multi_match"]
    assert all("^" not in field for field in baseline["fields"])
    assert build_query(q="  ")["query"]["bool"]["must"] == [{"match_all": {}}]


def test_legacy_es_document_id_is_url_encoded():
    async def run():
        service = ElasticSearchService(Settings(_env_file=None))
        await service.client.aclose()
        def handler(request):
            assert b"hep-th%2F9901001" in request.url.raw_path
            return httpx.Response(404, json={"found": False})
        service.client = httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(handler))
        assert await service.paper("hep-th/9901001") is None
        await service.close()
    asyncio.run(run())
