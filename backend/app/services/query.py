from datetime import date


def build_query(
    q: str = "", page: int = 1, size: int = 10,
    category_code: list[str] | None = None, date_from: date | None = None,
    date_to: date | None = None, min_words: int | None = None,
    max_words: int | None = None, sort: str = "relevance",
    mode: str = "multi_match", fuzzy: bool = False, ranking: str = "boosted",
) -> dict:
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
