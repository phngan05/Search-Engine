"""Reproducible retrieval metrics and warm-request concurrent HTTP latency testing."""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import math
import os
import platform
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx


def get_dcg(scores):
    """Calculate Discounted Cumulative Gain."""
    return sum((2**score - 1) / math.log2(rank + 1) for rank, score in enumerate(scores, 1))


def metrics(ids, relevant, k=10, complete=False):
    """Use graded judgments; recall is defined only for exhaustive judgments with positives."""
    if k < 1:
        raise ValueError("k must be positive")
    ids = list(dict.fromkeys(ids))[:k]
    positive_count = sum(v > 0 for v in relevant.values())
    hits = sum(relevant.get(i, 0) > 0 for i in ids)
    dcg = get_dcg([relevant.get(i, 0) for i in ids])
    idcg = get_dcg(sorted(relevant.values(), reverse=True)[:k])
    return {
        "precision_at_k": hits / k,
        "recall_at_k": hits / positive_count if complete and positive_count else None,
        "mrr_at_k": next((1 / rank for rank, i in enumerate(ids, 1) if relevant.get(i, 0) > 0), 0),
        "ndcg_at_k": dcg / idcg if idcg else 0.0,
        "returned": len(ids),
        "judged_retrieved": sum(i in relevant for i in ids),
        "relevant_retrieved": hits,
        "judged_relevant": positive_count,
    }


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, max(0, math.ceil(p * len(values)) - 1))]


def load_queries(path):
    queries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(queries, list) or not queries:
        raise ValueError("Query set must be a nonempty list")
    for query in queries:
        if not isinstance(query, dict) or any(not isinstance(query.get(key), str) or not query[key].strip()
                                              for key in ("id", "q", "intent")):
            raise ValueError("Every query requires a nonempty id, q and intent")
    if len({q["id"] for q in queries}) != len(queries):
        raise ValueError("Duplicate query IDs")
    return queries


def load_judgments(path, queries):
    judgments = {query["id"]: {} for query in queries}
    assessors = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required = {"query_id", "paper_id", "relevant", "assessor", "criterion"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing label columns: {required - set(reader.fieldnames or [])}")
        for line, row in enumerate(reader, 2):
            query_id, paper_id = row["query_id"], row["paper_id"]
            grade, assessor, criterion = ((row[field] or "").strip() for field in ("relevant", "assessor", "criterion"))
            if query_id not in judgments or not paper_id or not paper_id.strip():
                raise ValueError(f"Invalid query/document ID at label line {line}")
            if grade not in {"0", "1", "2"} or not assessor or not criterion:
                raise ValueError(f"Incomplete/invalid judgment at line {line}; use grade 0/1/2, assessor and criterion")
            if "pseudo" in assessor.lower() or "bootstrap" in assessor.lower() or "pseudo" in criterion.lower():
                raise ValueError(f"Pseudo-relevance labels are not valid quality judgments (line {line})")
            if paper_id in judgments[query_id]:
                raise ValueError(f"Duplicate judgment for {query_id}/{paper_id}")
            judgments[query_id][paper_id] = int(grade)
            assessors.add(assessor)
    return judgments, sorted(assessors)


def verify_complete_judgments(client, judgments, corpus_count):
    """Prove exhaustive coverage on small corpora using the actual match-all IDs."""
    if not 0 < corpus_count <= 10000:
        raise ValueError("Complete judgment verification supports 1..10000 documents only; use pooled evaluation for the full corpus")
    corpus_ids = set()
    for page in range(1, math.ceil(corpus_count / 100) + 1):
        response = client.get("/search", params={"q": "", "page": page, "size": 100, "sort": "oldest"})
        response.raise_for_status()
        corpus_ids.update(p["id"] for p in response.json()["items"])
    if len(corpus_ids) != corpus_count:
        raise ValueError("Corpus changed or match-all failed during complete judgment verification")
    for query_id, labels in judgments.items():
        if set(labels) != corpus_ids:
            raise ValueError(f"Labels for {query_id} do not cover exactly the current corpus")


def evaluate_query(query, items, labels, k, complete):
    ids = [p["id"] for p in items][:k]
    missing = set(ids) - set(labels)
    if missing:
        raise ValueError(f"Unjudged top-{k} documents for {query['id']}: {', '.join(sorted(missing))}. Re-pool and assess them before evaluating.")
    return {"query_id": query["id"], "q": query["q"], **metrics(ids, labels, k, complete)}


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--queries", type=Path, default=Path("evaluation/queries.json"))
    parser.add_argument("--labels", type=Path, default=Path("evaluation/relevance_labels.csv"))
    parser.add_argument("--output", type=Path, default=Path("evaluation/results/benchmark_warm.json"))
    parser.add_argument("--iterations", type=int, default=500)
    parser.add_argument("--warmup", type=int, default=50, help="Minimum concurrent warmup requests per ranking")
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--complete-judgments", action="store_true", help="Require labels for every document in a small corpus; enable true recall")
    parser.add_argument("--latency-only", action="store_true", help="Measure performance without making relevance claims")
    parser.add_argument("--expect-mode", choices=("demo", "elasticsearch"))
    parser.add_argument("--expect-corpus-count", type=int)
    parser.add_argument("--corpus-note", default="Not specified")
    parser.add_argument("--hardware-note", default="Not specified")
    args = parser.parse_args()
    if args.iterations < 1 or args.warmup < 0 or not 1 <= args.k <= 100 or args.concurrency < 1:
        parser.error("Invalid numeric arguments provided")
    if args.latency_only and args.complete_judgments:
        parser.error("--latency-only cannot be combined with --complete-judgments")

    queries = load_queries(args.queries)
    judgments, assessors = ({}, []) if args.latency_only else load_judgments(args.labels, queries)
    warmup_count = max(args.warmup, len(queries) * 2)
    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "machine": platform.platform(), "cpu": platform.processor() or platform.machine(), "logical_cpus": os.cpu_count(),
        "hardware_note": args.hardware_note, "corpus_note": args.corpus_note,
        "query_count": len(queries), "queries_sha256": file_hash(args.queries),
        "labels_sha256": None if args.latency_only else file_hash(args.labels), "assessors": assessors,
        "judgment_scope": "none" if args.latency_only else "complete" if args.complete_judgments else "pooled",
        "cache_state": "warm-requests (no cache residency guarantee)",
        "priming_passes": 3, "concurrency": args.concurrency, "iterations": args.iterations,
        "warmup_requested": args.warmup, "warmup": warmup_count, "k": args.k,
        "precision_denominator": "k (even with fewer returned results)",
        "recall_scope": "Only verified exhaustive judgments with positive labels; null otherwise",
        "ndcg_scope": "Ideal ranking over available judgments; pooled NDCG is not exhaustive corpus NDCG",
        "rankings": {},
    }
    limits = httpx.Limits(max_connections=args.concurrency + 10, max_keepalive_connections=args.concurrency + 5)
    with httpx.Client(base_url=args.url, timeout=30, limits=limits) as client:
        health = client.get("/health")
        health.raise_for_status()
        result["mode"] = health.json()["mode"]
        categories = client.get("/categories")
        categories.raise_for_status()
        result["corpus_count"] = categories.json()["total_papers"]
        if args.expect_mode and result["mode"] != args.expect_mode:
            raise ValueError(f"Expected mode {args.expect_mode}, got {result['mode']}")
        if args.expect_corpus_count is not None and result["corpus_count"] != args.expect_corpus_count:
            raise ValueError(f"Expected {args.expect_corpus_count} papers, got {result['corpus_count']}")
        if args.complete_judgments:
            verify_complete_judgments(client, judgments, result["corpus_count"])
        elif not args.latency_only:
            # A pooled set with demo IDs must never silently stand in for full arXiv judgments.
            if result["corpus_count"] > 30 and any(p.startswith("demo-") for labels in judgments.values() for p in labels):
                raise ValueError("Demo labels cannot evaluate the full corpus; supply its independently assessed pool")

        def search(query, ranking):
            response = client.get("/search", params={"q": query["q"], "size": args.k, "ranking": ranking})
            response.raise_for_status()
            payload = response.json()
            if payload["mode"] != result["mode"]:
                raise ValueError("Search mode changed during benchmark")
            return payload

        quality_rows = {}
        if not args.latency_only:
            # Validate both rankings before spending time measuring latency.
            for ranking in ("baseline", "boosted"):
                quality_rows[ranking] = [evaluate_query(query, search(query, ranking)["items"],
                    judgments[query["id"]], args.k, args.complete_judgments) for query in queries]

        print("Priming all queries for both ranking modes...", flush=True)
        for _ in range(result["priming_passes"]):
            for ranking in ("baseline", "boosted"):
                for query in queries:
                    search(query, ranking)

        for ranking in ("baseline", "boosted"):
            def fetch(i):
                start = time.perf_counter()
                payload = search(queries[i % len(queries)], ranking)
                return (time.perf_counter() - start) * 1000, payload["engine_took_ms"]

            with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as executor:
                list(executor.map(fetch, range(warmup_count)))
                start = time.perf_counter()
                timings = list(executor.map(fetch, range(args.iterations)))
                duration = time.perf_counter() - start
            latency, engine = zip(*timings)
            rows = quality_rows.get(ranking, [])
            recall = [r["recall_at_k"] for r in rows if r["recall_at_k"] is not None]
            result["rankings"][ranking] = {
                "queries": rows,
                "mean_precision_at_k": statistics.mean(r["precision_at_k"] for r in rows) if rows else None,
                "mean_recall_at_k": statistics.mean(recall) if recall else None,
                "mean_mrr_at_k": statistics.mean(r["mrr_at_k"] for r in rows) if rows else None,
                "mean_ndcg_at_k": statistics.mean(r["ndcg_at_k"] for r in rows) if rows else None,
                "latency_ms": {"p50": percentile(latency, .5), "p95": percentile(latency, .95), "max": max(latency)},
                # DemoSearchService reports a placeholder 0, not a timed search engine.
                "engine_latency_ms": {"p50": percentile(engine, .5), "p95": percentile(engine, .95), "max": max(engine)} if result["mode"] == "elasticsearch" else None,
                "duration_seconds": duration, "throughput_rps": args.iterations / duration,
            }
            print(f"Finished {ranking}: {args.iterations} measured requests", flush=True)
        categories = client.get("/categories")
        categories.raise_for_status()
        if categories.json()["total_papers"] != result["corpus_count"]:
            raise ValueError("Corpus count changed during benchmark")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote benchmark to {args.output}; mode={result['mode']}; corpus={result['corpus_count']}; threads={args.concurrency}")


if __name__ == "__main__":
    main()
