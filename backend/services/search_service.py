from elasticsearch import Elasticsearch

INDEX = "arxiv_papers"
SOURCE_FIELDS = ["id", "title", "category", "category_code", "published_date",
                 "authors", "first_author", "summary_word_count"]


class PaperSearch:
    def __init__(self, host="http://localhost:9200", index=INDEX):
        self.es = Elasticsearch(host, request_timeout=30)
        self.index = index

    @staticmethod
    def build_filters(categories=None, date_from=None, date_to=None,
                      min_words=None, max_words=None, author=None):
        """Filters run in filter context: no scoring, cached by Lucene -> fast."""
        f = []
        if categories:
            f.append({"terms": {"category_code": [c.lower() for c in categories]}})
        if date_from or date_to:
            rng = {}
            if date_from:
                rng["gte"] = date_from
            if date_to:
                rng["lte"] = date_to
            f.append({"range": {"published_date": rng}})
        if min_words or max_words:
            rng = {}
            if min_words:
                rng["gte"] = min_words
            if max_words:
                rng["lte"] = max_words
            f.append({"range": {"summary_word_count": rng}})
        if author:
            f.append({"match_phrase": {"authors": author}})
        return f

    def build_query(self, q: str, mode="best", fuzzy=False, recency_boost=False, filters=None):
        filters = filters or []

        if mode == "phrase":
            must = {"multi_match": {"query": q, "type": "phrase",
                                    "fields": ["title.exact^3", "summary.exact"], "slop": 1}}
            should = []
        elif mode == "all":                      
            must = {"multi_match": {"query": q, "type": "cross_fields", "operator": "and",
                                    "fields": ["title^3", "summary"]}}
            should = []
        else:                                     
            mm = {"query": q, "type": "best_fields", "tie_breaker": 0.3,
                  "fields": ["title^3", "summary"],
                  "minimum_should_match": "2<75%"}   
            if fuzzy:
                mm.update({"fuzziness": "AUTO", "prefix_length": 1, "max_expansions": 30})
            must = {"multi_match": mm}
            should = [
                {"match_phrase": {"title.exact": {"query": q, "slop": 2, "boost": 4}}},
                {"match_phrase": {"summary.exact": {"query": q, "slop": 3, "boost": 1.5}}},
            ]

        bool_q = {"must": [must], "should": should, "filter": filters}
        query = {"bool": bool_q}

        if recency_boost:
            query = {"function_score": {
                "query": query,
                "functions": [{"gauss": {"published_date": {
                    "origin": "now", "scale": "730d", "offset": "180d", "decay": 0.6}}}],
                "boost_mode": "multiply", "score_mode": "multiply"}}
        return query

    def search(self, q, categories=None, date_from=None, date_to=None, min_words=None,
               max_words=None, author=None, mode="best", fuzzy=False, recency_boost=False,
               size=10, offset=0, facets=True, highlight=True, sort_by_date=False):
        filters = self.build_filters(categories, date_from, date_to, min_words, max_words, author)
        body = {
            "query": self.build_query(q, mode, fuzzy, recency_boost, filters),
            "size": size, "from": offset,
            "_source": SOURCE_FIELDS,
            "track_total_hits": 10000,           
        }
        if sort_by_date:
            body["sort"] = [{"published_date": "desc"}, "_score"]
        if highlight:
            body["highlight"] = {
                "pre_tags": ["<em>"], "post_tags": ["</em>"],
                "fields": {"title": {"number_of_fragments": 0},
                           "summary": {"fragment_size": 220, "number_of_fragments": 2}}}
        if facets:
            body["aggs"] = {
                "by_category": {"terms": {"field": "category_code", "size": 10}},
                "by_year": {"date_histogram": {"field": "published_date",
                                               "calendar_interval": "year", "format": "yyyy"}},
                "words": {"stats": {"field": "summary_word_count"}},
            }
        return self.es.search(index=self.index, **body)

    def search_author(self, name, size=10, fuzzy=True):
        q = {"bool": {"should": [
            {"match_phrase": {"first_author": {"query": name, "boost": 3}}},
            {"match": {"authors": {"query": name, "operator": "and",
                                   "fuzziness": "AUTO" if fuzzy else 0}}}],
            "minimum_should_match": 1}}
        return self.es.search(index=self.index, query=q, size=size, _source=SOURCE_FIELDS,
                              sort=[{"published_date": "desc"}, "_score"])

    def autocomplete(self, prefix, size=8):
        return self.es.search(
            index=self.index, size=size, _source=["id", "title"],
            query={"match": {"title.suggest": {"query": prefix, "operator": "and"}}})

    def more_like_this(self, doc_id, size=10):
        q = {"more_like_this": {
            "fields": ["title", "summary"],
            "like": [{"_index": self.index, "_id": doc_id}],
            "min_term_freq": 1, "min_doc_freq": 3, "max_query_terms": 40,
            "minimum_should_match": "30%"}}
        return self.es.search(index=self.index, query=q, size=size, _source=SOURCE_FIELDS)

    def explain(self, q, doc_id):
        """Show BM25 breakdown (tf, idf, avgdl, k1, b) for one document."""
        return self.es.explain(index=self.index, id=doc_id,
                               query=self.build_query(q, filters=[]))

    def analyze(self, text, analyzer="sci_english_search"):
        r = self.es.indices.analyze(index=self.index, analyzer=analyzer, text=text)
        return [t["token"] for t in r["tokens"]]


def show(resp):
    total = resp["hits"]["total"]
    print(f"\n{total['value']}{'+' if total['relation'] == 'gte' else ''} hits  ({resp['took']} ms)\n")
    for h in resp["hits"]["hits"]:
        s = h["_source"]
        title = (h.get("highlight", {}).get("title") or [s["title"]])[0]
        print(f"[{h.get('_score') or 0:6.2f}] {s.get('id')}  {s.get('published_date', '')}  {s.get('category_code', '')}")
        print(f"         {title}")
        if s.get("first_author"):
            print(f"         {s['first_author']} et al.  ({s.get('summary_word_count', '?')} words)")
        for frag in h.get("highlight", {}).get("summary", [])[:1]:
            print(f"         ...{frag}...")
    aggs = resp.get("aggregations")
    if aggs:
        print("\ncategories:", {b["key"]: b["doc_count"] for b in aggs["by_category"]["buckets"]})
        print("years     :", {b["key_as_string"]: b["doc_count"] for b in aggs["by_year"]["buckets"]})
