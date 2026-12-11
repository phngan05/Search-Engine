"""Export a rank-blind candidate pool for independent 0/1/2 relevance judgments.

No relevance grades are inferred from a search engine's scores or ranking.
The checked-in demo labels were assessed separately using data/sample.jsonl.
"""
import argparse
import csv
from pathlib import Path

import httpx

from evaluation.evaluate import load_queries


def collect_pool(client, queries, depth):
    for query in queries:
        candidates = {}
        for ranking in ("baseline", "boosted"):
            response = client.get("/search", params={"q": query["q"], "size": depth, "ranking": ranking})
            response.raise_for_status()
            for paper in response.json()["items"]:
                candidates[paper["id"]] = paper
        # Remove rank, score and ranking mode; use deterministic paper-ID order.
        for paper_id, paper in sorted(candidates.items()):
            yield {
                "query_id": query["id"], "paper_id": paper_id,
                "relevant": "", "assessor": "", "criterion": "",
                "query": query["q"], "intent": query["intent"],
                "title": paper["title"], "summary": paper["summary"],
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--queries", type=Path, default=Path("evaluation/queries.json"))
    parser.add_argument("--output", type=Path, default=Path("evaluation/relevance_labels_full.csv"))
    parser.add_argument("--depth", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.depth <= 100:
        parser.error("depth must be between 1 and 100")
    if args.output.exists():
        parser.error(f"Refusing to overwrite existing judgments: {args.output}")
    queries = load_queries(args.queries)
    with httpx.Client(base_url=args.url, timeout=30) as client:
        health = client.get("/health")
        health.raise_for_status()
        if health.json()["mode"] != "elasticsearch":
            parser.error("Full-corpus pool requires Elasticsearch mode, not demo")
        rows = list(collect_pool(client, queries, args.depth))
    if not rows:
        parser.error("No candidate documents; verify the index and queries")
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} ungraded query/document pairs to {args.output}.")
    print("Assess title/summary against intent: 0 = not relevant, 1 = partially relevant, 2 = directly relevant.")
    print("Fill relevant, assessor and criterion for every row before running quality evaluation.")


if __name__ == "__main__":
    main()
