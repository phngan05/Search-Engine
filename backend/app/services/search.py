import html
import logging
import math
import re
from collections import Counter
from datetime import date
from difflib import get_close_matches

from elasticsearch import ApiError, AsyncElasticsearch, NotFoundError, TransportError

from ..core.config import CATEGORY_NAMES, Settings
from ..schemas.paper import Paper
from .query import build_query, build_suggest_query

logger = logging.getLogger(__name__)

UNAVAILABLE = "Search service is unavailable. Check Elasticsearch and ingest data."


class SearchUnavailable(Exception):
    """Raised for any Elasticsearch failure; the API maps it to a sanitized HTTP 503."""


def category_entry(bucket: dict) -> dict:
    """Turn a `category_code` terms bucket into {code, name, count}.

    The keyword normalizer lowercases bucket keys (cs.lg), so the original spelling
    (cs.LG) and the dataset's category name are read from one sample document.
    """
    key = bucket["key"]
    hits = bucket.get("sample", {}).get("hits", {}).get("hits", [])
    source = hits[0]["_source"] if hits else {}
    codes = source.get("category_code", [])
    code = next((c for c in codes if c.lower() == key), key)
    name = CATEGORY_NAMES.get(code) or (source.get("category") if len(codes) == 1 else None) or code
    return {"code": code, "name": name, "count": bucket["doc_count"]}


class ElasticSearchService:
    """Search repository backed by the official async Elasticsearch Python client.

    All cluster nodes are registered in the client's node pool: requests are
    round-robined across nodes, and a node that fails (connection error, timeout,
    429/502/503/504) is marked dead and the request is retried on another node.
    """
    mode = "elasticsearch"

    def __init__(self, settings: Settings, client: AsyncElasticsearch | None = None):
        self.index = settings.elasticsearch_index
        hosts = settings.elasticsearch_hosts
        if not hosts:
            raise ValueError("At least one Elasticsearch URL must be configured")
        api_key = settings.elasticsearch_api_key.get_secret_value() if settings.elasticsearch_api_key else None
        self.es = client or AsyncElasticsearch(
            hosts=hosts,
            api_key=api_key or None,
            request_timeout=settings.request_timeout,
            max_retries=settings.elasticsearch_max_retries,
            retry_on_timeout=True,
            retry_on_status=(429, 502, 503, 504),
        )

    async def close(self):
        await self.es.close()

    async def _call(self, method, *, allow_missing_doc=False, **kwargs):
        """Run one client call and return the JSON body; normalize every failure."""
        try:
            return (await method(**kwargs)).body
        except NotFoundError as exc:
            # A missing document ({"found": false}) is a normal 404; a missing index is an outage.
            if allow_missing_doc and isinstance(exc.body, dict) and exc.body.get("found") is False:
                return None
            logger.warning("Elasticsearch resource not found: %s", exc)
            raise SearchUnavailable(UNAVAILABLE) from exc
        except (ApiError, TransportError) as exc:
            logger.warning("Elasticsearch request failed: %s", exc)
            raise SearchUnavailable(UNAVAILABLE) from exc

    async def healthy(self):
        await self._call(self.es.count, index=self.index)

    async def search(self, **params):
        body = build_query(**params)
        body["from_"] = body.pop("from")  # `from` is a Python keyword; the client spells it from_
        result = await self._call(self.es.search, index=self.index, **body)
        return {"total": result["hits"]["total"]["value"], "engine_took_ms": result["took"],
                "items": [{**h["_source"], "score": h.get("_score"), "highlights": h.get("highlight", {})}
                          for h in result["hits"]["hits"]]}

    async def paper(self, paper_id: str):
        # The client URL-encodes the ID, so legacy arXiv IDs such as hep-th/9901001 work.
        result = await self._call(self.es.get, index=self.index, id=paper_id, allow_missing_doc=True)
        return result["_source"] if result else None

    async def categories(self):
        result = await self._call(
            self.es.search, index=self.index, size=0, track_total_hits=True,
            aggs={"categories": {
                "terms": {"field": "category_code", "size": 1000},
                "aggs": {"sample": {"top_hits": {"size": 1, "_source": ["category_code", "category"]}}},
            }},
        )
        return {"total_papers": result["hits"]["total"]["value"],
                "items": [category_entry(b) for b in result["aggregations"]["categories"]["buckets"]]}

    async def suggestions(self, q: str, limit: int):
        # Over-fetch so that duplicate titles (several arXiv versions) still leave `limit` items.
        result = await self._call(self.es.search, index=self.index, **build_suggest_query(q, limit * 2))
        return list(dict.fromkeys(h["_source"]["title"] for h in result["hits"]["hits"]))[:limit]


def tokens(text):
    return re.findall(r"\w+", text.lower())


class DemoSearchService:
    """Explicit offline fixture mode. Simplified BM25; never an implicit ES fallback."""
    mode = "demo"

    def __init__(self, settings: Settings):
        with settings.demo_data_path.open(encoding="utf-8") as source:
            self.papers = [Paper.model_validate_json(line).model_dump(mode="json") for line in source if line.strip()]
        self.counters = [Counter(tokens(" ".join([p["title"], p["summary"], p["authors"]]))) for p in self.papers]
        self.vocabulary = set().union(*(c.keys() for c in self.counters))
        self.average_length = sum(sum(c.values()) for c in self.counters) / max(len(self.papers), 1)
        self.df = Counter(t for c in self.counters for t in c)

    async def close(self):
        pass

    async def healthy(self):
        pass

    async def search(self, q="", page=1, size=10, category_code=None, date_from=None,
                     date_to=None, min_words=None, max_words=None, sort="relevance",
                     mode="multi_match", fuzzy=False, ranking="boosted"):
        terms = tokens(q)
        if fuzzy:
            terms = [t if t in self.vocabulary else next(iter(get_close_matches(t, sorted(self.vocabulary), 1, .75)), t) for t in terms]
        hits = []
        for paper, counter in zip(self.papers, self.counters):
            published = date.fromisoformat(paper["published_date"])
            if category_code and not set(category_code).intersection(paper["category_code"]):
                continue
            if (date_from and published < date_from) or (date_to and published > date_to):
                continue
            if (min_words is not None and paper["summary_word_count"] < min_words) or (max_words is not None and paper["summary_word_count"] > max_words):
                continue
            searchable = Counter(tokens(paper["summary"])) if mode == "match" else counter
            if not all(searchable[t] for t in terms):
                continue
            score = 0.0
            for term in terms:
                tf = searchable[term]
                idf = math.log(1 + (len(self.papers) - self.df[term] + .5) / (self.df[term] + .5))
                score += idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * sum(counter.values()) / self.average_length))
                if ranking == "boosted" and term in tokens(paper["title"]):
                    score += 2 * idf
            highlights = {}
            if terms:
                pattern = re.compile(r"\b(" + "|".join(re.escape(t) for t in terms) + r")\b", re.I)
                for field in ("title", "summary"):
                    highlights[field] = [pattern.sub(r"<em>\1</em>", html.escape(paper[field]))]
            hits.append({**paper, "score": round(score, 4), "highlights": highlights})
        hits.sort(key=lambda p: p["id"])
        hits.sort(key=lambda p: p["score"] if sort == "relevance" else p["published_date"], reverse=sort != "oldest")
        return {"total": len(hits), "engine_took_ms": 0, "items": hits[(page - 1) * size:page * size]}

    async def paper(self, paper_id):
        return next((p for p in self.papers if p["id"] == paper_id), None)

    async def categories(self):
        counts = Counter(c for p in self.papers for c in p["category_code"])
        return {"total_papers": len(self.papers), "items": [
            {"code": c, "name": CATEGORY_NAMES.get(c, c), "count": n}
            for c, n in counts.most_common()]}

    async def suggestions(self, q, limit):
        terms = tokens(q)
        return [p["title"] for p in self.papers if all(any(word.startswith(t) for word in tokens(p["title"])) for t in terms)][:limit]
