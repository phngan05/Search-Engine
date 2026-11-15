import html
import json
import math
import re
from collections import Counter
from datetime import date
from difflib import get_close_matches

import httpx

from ..core.config import CATEGORY_NAMES, Settings
from ..schemas.paper import Paper
from .query import build_query


class SearchUnavailable(Exception):
    pass


class ElasticSearchService:
    mode = "elasticsearch"

    def __init__(self, settings: Settings):
        self.index = settings.elasticsearch_index
        urls = [url.strip() for url in settings.elasticsearch_url.split(",") if url.strip()]
        if not urls:
            raise ValueError("At least one Elasticsearch URL must be configured")
        self.clients = [
            httpx.AsyncClient(base_url=url, timeout=settings.request_timeout)
            for url in urls
        ]
        self.next_client = 0

    async def close(self):
        for client in self.clients:
            await client.aclose()

    async def request(self, method: str, path: str, **kwargs):
        start = self.next_client
        self.next_client = (self.next_client + 1) % len(self.clients)
        last_error = None
        for offset in range(len(self.clients)):
            client = self.clients[(start + offset) % len(self.clients)]
            try:
                response = await client.request(method, path, **kwargs)
                if response.status_code == 404 and "/_doc/" in path:
                    return None
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 429 and exc.response.status_code < 500:
                    raise SearchUnavailable(
                        "Search service is unavailable. Check Elasticsearch and ingest data."
                    ) from exc
                last_error = exc
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
        raise SearchUnavailable(
            "Search service is unavailable. Check Elasticsearch and ingest data."
        ) from last_error

    async def healthy(self):
        await self.request("GET", f"/{self.index}/_count")

    async def search(self, **params):
        result = await self.request("POST", f"/{self.index}/_search", json=build_query(**params))
        return {"total": result["hits"]["total"]["value"], "engine_took_ms": result["took"],
                "items": [{**h["_source"], "score": h.get("_score"), "highlights": h.get("highlight", {})}
                          for h in result["hits"]["hits"]]}

    async def paper(self, paper_id: str):
        # Encode legacy arXiv IDs, e.g. hep-th/9901001, as a single ES document ID.
        from urllib.parse import quote
        result = await self.request("GET", f"/{self.index}/_doc/{quote(paper_id, safe='')}")
        return result["_source"] if result else None

    async def categories(self):
        result = await self.request("POST", f"/{self.index}/_search", json={
            "size": 0, "track_total_hits": True,
            "aggs": {"categories": {"terms": {"field": "category_code", "size": 1000}}},
        })
        return {"total_papers": result["hits"]["total"]["value"], "items": [
            {"code": b["key"], "name": CATEGORY_NAMES.get(b["key"], b["key"]), "count": b["doc_count"]}
            for b in result["aggregations"]["categories"]["buckets"]]}

    async def suggestions(self, q: str, limit: int):
        result = await self.request("POST", f"/{self.index}/_search", json={
            "size": limit, "_source": ["title"],
            "query": {"multi_match": {"query": q, "type": "bool_prefix",
                       "fields": ["title.suggest", "title.suggest._2gram", "title.suggest._3gram"]}},
        })
        return list(dict.fromkeys(h["_source"]["title"] for h in result["hits"]["hits"]))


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
