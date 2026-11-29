from datetime import date

from backend.app.services.query import build_query, build_suggest_query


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
    assert text["fuzziness"] == "AUTO:4,12" and text["prefix_length"] == 2
    baseline = build_query(q="retrieval", ranking="baseline")["query"]["bool"]["must"][0]["multi_match"]
    assert all("^" not in field for field in baseline["fields"])
    assert build_query(q="  ")["query"]["bool"]["must"] == [{"match_all": {}}]


def test_fuzzy_multi_match_caps_edits_and_boosts_verbatim_matches():
    text = build_query(q="transfomer", fuzzy=True)["query"]["bool"]["must"][0]["bool"]
    fuzzy, exact = (clause["multi_match"] for clause in text["should"])
    assert text["minimum_should_match"] == 1
    assert fuzzy["fuzziness"] == "AUTO:4,12" and fuzzy["prefix_length"] == 2
    assert "fuzziness" not in exact and "prefix_length" not in exact
    assert exact["boost"] > 1
    assert fuzzy["fields"] == exact["fields"] == ["title^3", "summary", "authors"]


def test_suggest_query_requires_every_word_and_prefixes_the_last():
    body = build_suggest_query("graph neu", 10)
    assert body["size"] == 10 and body["_source"] == ["title"]
    should = body["query"]["bool"]["should"]
    assert body["query"]["bool"]["minimum_should_match"] == 1
    assert {"match_bool_prefix": {"title.suggest": {"query": "graph neu", "operator": "and"}}} in should
    assert should[0]["match_phrase_prefix"]["title.exact"]["boost"] > 1
