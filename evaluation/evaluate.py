"""Reproducible retrieval metrics plus warmed API/engine latency. No invented judgments."""
import argparse
import csv
import json
import math
import os
import platform
import statistics
import time
from pathlib import Path

import httpx


def metrics(ids, relevant, k=10, complete=False):
    ids = list(dict.fromkeys(ids))[:k]
    hits = sum(i in relevant for i in ids)
    return {"precision_at_k": hits / k,
            "recall_at_k": hits / len(relevant) if complete and relevant else None,
            "mrr_at_k": next((1 / rank for rank, i in enumerate(ids, 1) if i in relevant), 0),
            "returned": len(ids), "relevant_retrieved": hits, "judged_relevant": len(relevant)}


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, max(0, math.ceil(p * len(values)) - 1))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--queries", type=Path, default=Path("evaluation/queries.json"))
    parser.add_argument("--labels", type=Path, default=Path("evaluation/relevance_labels.csv"))
    parser.add_argument("--output", type=Path, default=Path("evaluation/results/benchmark.json"))
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--corpus-note", default="synthetic 30-document fixture")
    parser.add_argument("--hardware-note", default="Not supplied; add RAM and runtime/container limits for formal benchmarks")
    args = parser.parse_args()
    if args.iterations < 1 or args.warmup < 0 or not 1 <= args.k <= 100:
        parser.error("iterations >= 1, warmup >= 0, and 1 <= k <= 100 required")
    queries = json.loads(args.queries.read_text(encoding="utf-8"))
    if not queries:
        parser.error("query set must not be empty")
    judgments = {}
    with args.labels.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            judgments.setdefault(row["query_id"], {})[row["paper_id"]] = int(row["relevant"])
    result = {"machine": platform.platform(), "cpu": platform.processor(), "logical_cpus": os.cpu_count(), "hardware_note": args.hardware_note, "corpus_note": args.corpus_note,
              "concurrency": 1, "iterations": args.iterations, "warmup": args.warmup,
              "k": args.k, "precision_denominator": "k (even with fewer returned results)",
              "recall_scope": "Only complete labeled corpus; null for partial judgments", "rankings": {}}
    with httpx.Client(base_url=args.url, timeout=30) as client:
        health = client.get("/health")
        health.raise_for_status()
        result["mode"] = health.json()["mode"]
        categories = client.get("/categories")
        categories.raise_for_status()
        result["corpus_count"] = categories.json()["total_papers"]
        corpus_ids = None
        if any(query.get("judgments_complete") for query in queries):
            if result["corpus_count"] > 10000:
                raise ValueError("Exhaustive recall above 10,000 documents requires an external verified corpus judgment manifest; mark partial judgments incomplete")
            corpus_ids = set()
            for page in range(1, math.ceil(result["corpus_count"] / 100) + 1):
                response = client.get("/search", params={"size": 100, "page": page})
                response.raise_for_status()
                corpus_ids.update(p["id"] for p in response.json()["items"])
            if len(corpus_ids) != result["corpus_count"]:
                raise ValueError("Corpus changed during evaluation; rerun on a stable index")
        for ranking in ("baseline", "boosted"):
            rows = []
            for query in queries:
                labels = judgments.get(query["id"], {})
                if not labels:
                    raise ValueError(f"No judgments for {query['id']}")
                complete = query.get("judgments_complete", False)
                if complete and set(labels) != corpus_ids:
                    raise ValueError("Complete recall requires judgments for every document in this corpus")
                response = client.get("/search", params={"q": query["q"], "size": args.k, "ranking": ranking})
                response.raise_for_status()
                rows.append({"query_id": query["id"], "q": query["q"], **metrics(
                    [p["id"] for p in response.json()["items"]], {i for i, r in labels.items() if r > 0}, args.k, complete)})
            latency, engine = [], []
            for i in range(args.warmup + args.iterations):
                start = time.perf_counter()
                response = client.get("/search", params={"q": queries[i % len(queries)]["q"], "size": args.k, "ranking": ranking})
                response.raise_for_status()
                elapsed = (time.perf_counter() - start) * 1000
                if i >= args.warmup:
                    latency.append(elapsed)
                    engine.append(response.json()["engine_took_ms"])
            recall = [r["recall_at_k"] for r in rows if r["recall_at_k"] is not None]
            result["rankings"][ranking] = {"queries": rows,
                "mean_precision_at_k": statistics.mean(r["precision_at_k"] for r in rows),
                "mean_recall_at_k": statistics.mean(recall) if recall else None,
                "mean_mrr_at_k": statistics.mean(r["mrr_at_k"] for r in rows),
                "latency_ms": {"p50": percentile(latency, .5), "p95": percentile(latency, .95), "max": max(latency)},
                "engine_latency_ms": {"p50": percentile(engine, .5), "p95": percentile(engine, .95), "max": max(engine)}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote benchmark to {args.output}; mode={result['mode']}; corpus={result['corpus_count']}")


if __name__ == "__main__":
    main()
