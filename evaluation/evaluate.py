"""Reproducible retrieval metrics (Precision, Recall, MRR, NDCG) plus Warm-Cache concurrent API latency testing."""
import argparse
import concurrent.futures
import csv
import json
import math
import os
import platform
import statistics
import time
from pathlib import Path

import httpx


def get_dcg(scores):
    """Calculate Discounted Cumulative Gain."""
    return sum((2**score - 1) / math.log2(rank + 1) for rank, score in enumerate(scores, 1))


def metrics(ids, relevant, k=10, complete=False):
    """Calculate standard IR metrics including NDCG@K."""
    ids = list(dict.fromkeys(ids))[:k]
    hits = sum(1 for i in ids if i in relevant and relevant[i] > 0)
    
    retrieved_scores = [relevant.get(i, 0) for i in ids]
    ideal_scores = sorted([score for score in relevant.values() if score > 0], reverse=True)[:k]
    dcg = get_dcg(retrieved_scores)
    idcg = get_dcg(ideal_scores)
    ndcg = dcg / idcg if idcg > 0 else 0.0

    return {
        "precision_at_k": hits / k,
        "recall_at_k": hits / len([v for v in relevant.values() if v > 0]) if complete and relevant else None,
        "mrr_at_k": next((1 / rank for rank, i in enumerate(ids, 1) if i in relevant and relevant[i] > 0), 0),
        "ndcg_at_k": ndcg,
        "returned": len(ids), 
        "relevant_retrieved": hits, 
        "judged_relevant": len([v for v in relevant.values() if v > 0])
    }


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, max(0, math.ceil(p * len(values)) - 1))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--queries", type=Path, default=Path("evaluation/queries.json"))
    parser.add_argument("--labels", type=Path, default=Path("evaluation/relevance_labels.csv"))
    parser.add_argument("--output", type=Path, default=Path("evaluation/results/benchmark_warm.json"))
    parser.add_argument("--iterations", type=int, default=500)
    parser.add_argument("--warmup", type=int, default=50, help="Warmup requests per ranking mode (should be >= len(queries))")
    parser.add_argument("--concurrency", type=int, default=20, help="Number of concurrent requests for stress testing")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--corpus-note", default="Full arXiv papers (Warm-cache benchmark)")
    parser.add_argument("--hardware-note", default="Docker 3-node ES cluster, 6GB RAM")
    args = parser.parse_args()
    
    if args.iterations < 1 or args.warmup < 0 or not 1 <= args.k <= 100 or args.concurrency < 1:
        parser.error("Invalid numeric arguments provided.")
        
    queries = json.loads(args.queries.read_text(encoding="utf-8"))
    if not queries:
        parser.error("query set must not be empty")
        
    judgments = {}
    with args.labels.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            judgments.setdefault(row["query_id"], {})[row["paper_id"]] = int(row["relevant"])
            
    result = {
        "machine": platform.platform(), "cpu": platform.processor(), "logical_cpus": os.cpu_count(),
        "hardware_note": args.hardware_note, "corpus_note": args.corpus_note,
        "cache_state": "warm-cache",
        "concurrency": args.concurrency, "iterations": args.iterations, "warmup": args.warmup,
        "k": args.k, "precision_denominator": "k (even with fewer returned results)",
        "recall_scope": "Only complete labeled corpus; null for partial judgments", "rankings": {}
    }
    
    limits = httpx.Limits(max_connections=args.concurrency + 10, max_keepalive_connections=args.concurrency + 5)
    
    with httpx.Client(base_url=args.url, timeout=30, limits=limits) as client:
        health = client.get("/health")
        health.raise_for_status()
        result["mode"] = health.json()["mode"]
        
        categories = client.get("/categories")
        categories.raise_for_status()
        result["corpus_count"] = categories.json()["total_papers"]
        
        if any(query.get("judgments_complete") for query in queries):
            if result["corpus_count"] > 10000:
                raise ValueError("Exhaustive recall above 10,000 documents requires an external verified corpus judgment manifest")

        print("Priming OS Filesystem Cache & Elasticsearch Query Cache across all queries...")
        for _ in range(3):
            for r_mode in ("baseline", "boosted"):
                for q_item in queries:
                    res = client.get("/search", params={"q": q_item["q"], "size": args.k, "ranking": r_mode})
                    res.raise_for_status()
                    
        for ranking in ("baseline", "boosted"):
            rows = []
            for query in queries:
                labels = judgments.get(query["id"], {})
                if not labels:
                    raise ValueError(f"No judgments for {query['id']}")
                complete = query.get("judgments_complete", False)
                
                response = client.get("/search", params={"q": query["q"], "size": args.k, "ranking": ranking})
                response.raise_for_status()
                
                rows.append({
                    "query_id": query["id"], "q": query["q"], 
                    **metrics([p["id"] for p in response.json()["items"]], labels, args.k, complete)
                })
                
            def fetch(i):
                start = time.perf_counter()
                q = queries[i % len(queries)]["q"]
                res = client.get("/search", params={"q": q, "size": args.k, "ranking": ranking})
                res.raise_for_status()
                return (time.perf_counter() - start) * 1000, res.json()["engine_took_ms"]

            warmup_count = max(args.warmup, len(queries) * 2)
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as executor:
                list(executor.map(fetch, range(warmup_count)))

            latency, engine = [], []
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as executor:
                for elapsed, eng_ms in executor.map(fetch, range(args.iterations)):
                    latency.append(elapsed)
                    engine.append(eng_ms)
                    
            recall = [r["recall_at_k"] for r in rows if r["recall_at_k"] is not None]
            result["rankings"][ranking] = {
                "queries": rows,
                "mean_precision_at_k": statistics.mean(r["precision_at_k"] for r in rows),
                "mean_recall_at_k": statistics.mean(recall) if recall else None,
                "mean_mrr_at_k": statistics.mean(r["mrr_at_k"] for r in rows),
                "mean_ndcg_at_k": statistics.mean(r["ndcg_at_k"] for r in rows),
                "latency_ms": {"p50": percentile(latency, .5), "p95": percentile(latency, .95), "max": max(latency)},
                "engine_latency_ms": {"p50": percentile(engine, .5), "p95": percentile(engine, .95), "max": max(engine)}
            }
            
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote warm-cache benchmark to {args.output}; mode={result['mode']}; corpus={result['corpus_count']}; threads={args.concurrency}")


if __name__ == "__main__":
    main()