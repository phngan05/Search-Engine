"""Exhaustive synthetic-fixture judgments only. Replace with human judgments for real data."""
import csv
import json
from pathlib import Path


QUERIES = [
    ("neural retrieval", [1, 3, 4]), ("scientific search", [1, 2, 4, 5, 6, 11]),
    ("citation", [2, 11]), ("BM25", [4]), ("query expansion", [1, 5]),
    ("vision transformers", [8]), ("image reconstruction", [9]), ("object detection", [10]),
    ("language models", [10, 11, 12, 13, 14]), ("retrieval augmented generation", [11, 12]),
    ("summarization", [13]), ("graph neural networks", [15]), ("federated learning", [16]),
    ("deep learning", [17]), ("uncertainty", [9, 15, 18, 25]), ("Bayesian optimization", [19]),
    ("distributed training", [20]), ("streaming pipelines", [21]), ("resource scheduling", [22]),
    ("quantum", [23, 24]), ("galaxies", [25]), ("exoplanets", [26]),
    ("convex optimization", [27]), ("gradient", [28]), ("artificial intelligence", [29, 30]),
]


def main():
    folder = Path(__file__).parent
    queries = [{"id": f"q{i + 1:02d}", "q": q, "judgments_complete": True} for i, (q, _) in enumerate(QUERIES)]
    (folder / "queries.json").write_text(json.dumps(queries, indent=2), encoding="utf-8")
    with (folder / "relevance_labels.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["query_id", "paper_id", "relevant", "assessor", "criterion"])
        for query, (_, relevant) in zip(queries, QUERIES):
            for paper in range(1, 31):
                writer.writerow([query["id"], f"demo-{paper:03d}", int(paper in relevant), "synthetic-fixture-author", "Primary topic or explicit discussion in synthetic abstract"])


if __name__ == "__main__":
    main()
