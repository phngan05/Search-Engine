import csv
import json
import math
import runpy
from pathlib import Path

import httpx
import pytest

from evaluation.evaluate import evaluate_query, load_judgments, load_queries, metrics, percentile, verify_complete_judgments
from evaluation.make_fixture_labels import collect_pool


def test_fixed_denominator_and_partial_recall():
    result = metrics(["a", "b"], {"a": 2, "b": 0, "c": 1}, k=10)
    assert result["precision_at_k"] == .1
    assert result["recall_at_k"] is None
    assert result["mrr_at_k"] == 1
    assert metrics(["b", "a", "a"], {"a": 2, "c": 1}, k=10, complete=True)["recall_at_k"] == .5
    assert metrics([], {}, complete=True)["recall_at_k"] is None
    assert metrics(["b"], {"b": 0}, complete=True)["recall_at_k"] is None


def test_graded_ndcg_and_duplicates():
    result = metrics(["b", "a", "a", "c"], {"a": 2, "b": 1, "c": 0}, k=3, complete=True)
    assert result["ndcg_at_k"] == pytest.approx((1 + 3 / math.log2(3)) / (3 + 1 / math.log2(3)))
    assert result["returned"] == 3
    assert result["recall_at_k"] == 1
    assert metrics(["c", "a"], {"a": 2, "c": 0}, k=2)["mrr_at_k"] == .5
    assert metrics([], {"a": 0}, k=1)["ndcg_at_k"] == 0


def test_latency_nearest_rank():
    assert percentile(list(range(1, 101)), .95) == 95


def test_reject_unjudged_retrieval():
    with pytest.raises(ValueError, match="Unjudged"):
        evaluate_query({"id": "q1", "q": "test"}, [{"id": "unknown"}], {"a": 2}, 10, False)


@pytest.mark.parametrize("grade,assessor", [("", "reviewer"), ("3", "reviewer"), ("2", "auto-bootstrap"), ("1", "")])
def test_reject_invalid_or_pseudo_labels(tmp_path, grade, assessor):
    path = tmp_path / "labels.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["query_id", "paper_id", "relevant", "assessor", "criterion"])
        writer.writerow(["q1", "a", grade, assessor, "reviewed title and abstract"])
    with pytest.raises(ValueError):
        load_judgments(path, [{"id": "q1"}])


def test_checked_in_judgments_cover_fixture():
    queries = load_queries(Path("evaluation/queries.json"))
    judgments, assessors = load_judgments(Path("evaluation/relevance_labels.csv"), queries)
    ids = {json.loads(line)["id"] for line in Path("data/sample.jsonl").read_text().splitlines() if line.strip()}
    assert len(queries) == 20 and len(ids) == 30
    assert all(set(labels) == ids and 2 in labels.values() for labels in judgments.values())
    assert assessors == ["llm-content-review"]


def test_complete_judgments_must_match_corpus_ids():
    def response(request):
        return httpx.Response(200, json={"items": [{"id": "a"}, {"id": "b"}]})
    with httpx.Client(base_url="http://test", transport=httpx.MockTransport(response)) as client:
        verify_complete_judgments(client, {"q1": {"a": 2, "b": 0}}, 2)
        with pytest.raises(ValueError, match="exactly"):
            verify_complete_judgments(client, {"q1": {"a": 2, "c": 0}}, 2)


def test_pool_unions_rankings_without_assigning_grades():
    def response(request):
        ids = ["b", "a"] if request.url.params["ranking"] == "baseline" else ["c", "b"]
        return httpx.Response(200, json={"items": [{"id": i, "title": i, "summary": i, "score": 10} for i in ids]})
    with httpx.Client(base_url="http://test", transport=httpx.MockTransport(response)) as client:
        rows = list(collect_pool(client, [{"id": "q1", "q": "test", "intent": "topic"}], 10))
    assert [row["paper_id"] for row in rows] == ["a", "b", "c"]
    assert all(row["relevant"] == row["assessor"] == row["criterion"] == "" for row in rows)
    assert all("score" not in row and "ranking" not in row for row in rows)


def test_first_author_dashboard_matches_mapping_and_saved_objects():
    mapping = json.loads(Path("elasticsearch/mappings/paper_index.json").read_text())
    fields = mapping["mappings"]["properties"]["first_author"]["fields"]
    assert fields["raw"]["type"] == "keyword"
    generate = runpy.run_path("elasticsearch/kibana/generate.py")["objects"]
    generated = generate()
    saved = [json.loads(line) for line in Path("elasticsearch/kibana/dashboard.ndjson").read_text().splitlines()]
    assert generated == saved
    chart = next(item for item in saved if item["id"] == "atlas-authors")
    spec = json.loads(json.loads(chart["attributes"]["visState"])["params"]["spec"])
    assert spec["data"]["url"]["body"]["aggs"]["values"]["terms"]["field"] == "first_author.raw"
