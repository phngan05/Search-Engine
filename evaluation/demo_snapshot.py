"""Reproduce the Dev Tools demo: analyzer tokens, baseline-vs-boosted ranks, fuzzy before/after.

Run against the full-corpus index, e.g.:
    python -m evaluation.demo_snapshot --index papers-real-v1

Each block prints the same request that can be pasted into Kibana Dev Tools.
"""
import argparse
import json
from pathlib import Path

import httpx

ANALYZER_TEXT = "Transformers for Retrieval: A Simplified $O(n^2)$ Approach"
RANKING_QUERY = "vision transformers"
FUZZY_TYPO = "transfomer"
FUZZY_CONFIG = {"fuzziness": "AUTO:4,12", "prefix_length": 2}


def text_query(q, fields, fuzzy=None):
    options = {"query": q, "operator": "and", "type": "best_fields", "fields": fields}
    if not fuzzy:
        return {"multi_match": options}
    options.update({k: v for k, v in fuzzy.items() if k in ("fuzziness", "prefix_length")})
    if not fuzzy.get("exact_boost"):
        return {"multi_match": options}
    return {"bool": {"should": [
        {"multi_match": options},
        {"multi_match": {**{k: v for k, v in options.items() if k not in ("fuzziness", "prefix_length")},
                         "boost": fuzzy["exact_boost"]}},
    ], "minimum_should_match": 1}}


def search(client, index, body):
    response = client.post(f"/{index}/_search", json=body)
    response.raise_for_status()
    hits = response.json()["hits"]
    return {"total": hits["total"]["value"], "hits": [
        {"id": h["_id"], "score": round(h["_score"], 3), "title": h["_source"]["title"]}
        for h in hits["hits"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:9200")
    parser.add_argument("--index", default="papers-real-v1")
    parser.add_argument("--size", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("results") / "demo_snapshot.json")
    args = parser.parse_args()

    result = {"index": args.index, "analyzer_text": ANALYZER_TEXT, "analyzers": {}, "rankings": {}, "fuzzy": {}}
    with httpx.Client(base_url=args.url, timeout=30) as client:
        for analyzer in ("sci_english_index", "sci_english_search"):
            response = client.post(f"/{args.index}/_analyze", json={"analyzer": analyzer, "text": ANALYZER_TEXT})
            response.raise_for_status()
            result["analyzers"][analyzer] = [t["token"] for t in response.json()["tokens"]]
            print(f"_analyze {analyzer}: {result['analyzers'][analyzer]}")

        for ranking, fields in (("baseline", ["title", "summary", "authors"]),
                                ("boosted", ["title^3", "summary", "authors"])):
            body = {"size": args.size, "_source": ["title"], "query": text_query(RANKING_QUERY, fields),
                    "sort": [{"_score": "desc"}, {"id": "asc"}]}
            result["rankings"][ranking] = {"query": RANKING_QUERY, **search(client, args.index, body)}
            print(f"\n[{ranking}] q={RANKING_QUERY!r} total={result['rankings'][ranking]['total']}")
            for hit in result["rankings"][ranking]["hits"]:
                print(f"  {hit['score']:>8}  {hit['title'][:88]}")

        fuzzy_body = {
            "size": args.size,
            "_source": ["title"],
            "query": text_query(FUZZY_TYPO, ["title^3", "summary", "authors"], FUZZY_CONFIG),
            "sort": [{"_score": "desc"}, {"id": "asc"}],
        }
        result["fuzzy"] = {"query": FUZZY_TYPO, "config": FUZZY_CONFIG, **search(client, args.index, fuzzy_body)}
        print(f"\n[fuzzy] q={FUZZY_TYPO!r} config={FUZZY_CONFIG} total={result['fuzzy']['total']}")
        for hit in result["fuzzy"]["hits"]:
            print(f"  {hit['score']:>8}  {hit['title'][:88]}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {args.output}")


if __name__ == "__main__":
    main()
