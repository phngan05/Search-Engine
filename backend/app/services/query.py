"""Pure functions that translate API parameters into Elasticsearch Query DSL."""
from datetime import date


def build_query(
    q: str = "", page: int = 1, size: int = 10,
    category_code: list[str] | None = None, date_from: date | None = None,
    date_to: date | None = None, min_words: int | None = None,
    max_words: int | None = None, sort: str = "relevance",
    mode: str = "multi_match", fuzzy: bool = False, ranking: str = "boosted",
) -> dict:
    """Search body for GET /search.

    Text relevance (BM25) lives in `bool.must`; category/date/word-count limits go in
    `bool.filter`, which is cached and does not affect the score.
    """
    filters = []
    if category_code:
        filters.append({"terms": {"category_code": category_code}})
    dates = {k: v.isoformat() for k, v in (("gte", date_from), ("lte", date_to)) if v}
    if dates:
        filters.append({"range": {"published_date": dates}})
    words = {k: v for k, v in (("gte", min_words), ("lte", max_words)) if v is not None}
    if words:
        filters.append({"range": {"summary_word_count": words}})
    text_query: dict = {"match_all": {}}
    if q.strip():
        options = {"query": q, "operator": "and"}
        if fuzzy:
            options.update(fuzziness="AUTO", prefix_length=1)
        text_query = (
            {"match": {"summary": options}} if mode == "match" else
            {"multi_match": {**options, "type": "best_fields", "fields":
                ["title^3", "summary", "authors"] if ranking == "boosted"
                else ["title", "summary", "authors"]}}
        )
    sorts = {
        "relevance": [{"_score": "desc"}, {"id": "asc"}],
        "newest": [{"published_date": "desc"}, {"id": "asc"}],
        "oldest": [{"published_date": "asc"}, {"id": "asc"}],
    }
    return {
        "from": (page - 1) * size, "size": size, "track_total_hits": True,
        "query": {"bool": {"must": [text_query], "filter": filters}},
        "sort": sorts[sort],
        "highlight": {"encoder": "html", "pre_tags": ["<em>"], "post_tags": ["</em>"],
                      "fields": {"title": {"number_of_fragments": 0},
                                 "summary": {"fragment_size": 280, "number_of_fragments": 1}}},
    }


def build_suggest_query(q: str, size: int) -> dict:
    """Search body for GET /suggestions (search-as-you-type on titles).

    Every typed word must match a title word, the last one as a prefix:
    - `title.suggest` is edge-n-gram indexed, so prefixes are cheap term lookups;
    - `title.exact` covers words longer than the 15-char n-gram limit;
    - titles containing the words in the typed order (phrase prefix) rank first.
    """
    return {
        "size": size, "_source": ["title"],
        "query": {"bool": {"should": [
            {"match_phrase_prefix": {"title.exact": {"query": q, "max_expansions": 50, "boost": 3}}},
            {"match_bool_prefix": {"title.suggest": {"query": q, "operator": "and"}}},
            {"match_bool_prefix": {"title.exact": {"query": q, "operator": "and"}}},
        ], "minimum_should_match": 1}},
    }
