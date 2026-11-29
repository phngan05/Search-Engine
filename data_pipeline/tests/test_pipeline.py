import csv
import json
from pathlib import Path

import httpx
import pytest

from data_pipeline.src.index import bulk_batch
from data_pipeline.src.preprocess import normalize, preprocess


def raw(**changes):
    return {"id": "1234.56789", "title": "  A\n paper ", "abstract": "  Two   words ", "authors": "First Author and Second Author", "categories": "cs.IR cs.LG", "versions": [{"created": "Mon, 2 Apr 2007 19:18:42 GMT"}], "update_date": "2007-04-03", **changes}


def test_normalize_arxiv():
    paper = normalize(raw(authors_parsed=[["Nguyen", "Linh", ""], ["Tran", "An", ""]]))
    assert paper["first_author"] == "Linh Nguyen"
    assert paper["published_date"] == "2007-04-02"
    assert paper["updated_date"] == "2007-04-03"
    assert paper["summary_word_count"] == 2
    assert paper["title"] == "A paper"
    assert paper["category_code"] == ["cs.IR", "cs.LG"]


def test_actual_kaggle_csv_export():
    paper = normalize({"id": "cs-9308101v1", "title": "Dynamic Backtracking",
        "category": "Artificial Intelligence", "category_code": "cs.AI",
        "published_date": "8/1/93", "updated_date": "10/16/1998",
        "authors": "['M. L. Ginsberg', \"O'Neil\"]", "first_author": "'M. L. Ginsberg'",
        "summary": "Some   research\nresults", "summary_word_count": "999"})
    assert paper["published_date"] == "1993-08-01"
    assert paper["updated_date"] == "1998-10-16"
    assert paper["authors"] == "M. L. Ginsberg, O'Neil"
    assert paper["first_author"] == "M. L. Ginsberg"
    assert paper["summary_word_count"] == 3
    assert paper["category"] == "Artificial Intelligence"


@pytest.mark.parametrize("value", ["['unfinished'", "[123]", "[__import__('os').system('never-run')]"])
def test_reject_malformed_serialized_authors(value):
    with pytest.raises(ValueError, match="author"):
        normalize(raw(authors=value))


@pytest.mark.parametrize("changes", [{"authors": ""}, {"title": ""}, {"versions": []}, {"categories": ""}, {"categories": "", "category": "Artificial Intelligence"}, {"update_date": "bad"}, {"update_date": "2000-01-01"}])
def test_reject_invalid(changes):
    with pytest.raises(ValueError):
        normalize(raw(**changes))


def test_dedupe_errors_and_reproducible_reservoir(tmp_path):
    source = tmp_path / "input.jsonl"
    rows = [raw(id=f"id-{i}") for i in range(25)] + [raw(id="id-1"), raw(title="")]
    source.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot-json\n", encoding="utf-8")
    first, second = tmp_path / "one.jsonl", tmp_path / "two.jsonl"
    stats = preprocess(source, first, sample_size=7, seed=42)
    preprocess(source, second, sample_size=7, seed=42)
    assert first.read_bytes() == second.read_bytes()
    assert stats["input"] == 28 and stats["valid_unique"] == 25
    assert stats["duplicates"] == 1 and stats["invalid"] == 2 and stats["output"] == 7
    assert len(first.with_suffix(".errors.jsonl").read_text().splitlines()) == 2
    assert len(stats["source_sha256"]) == 64


def test_csv_and_missing_author(tmp_path):
    source = tmp_path / "papers.csv"
    source.write_text('id,title,abstract,authors,categories,published\n1,Title,Some words,An Tran,cs.IR,2024-01-01\n', encoding="utf-8")
    assert preprocess(source, tmp_path / "out.jsonl")["output"] == 1


def test_csv_batch_matches_row_normalization(tmp_path):
    source = tmp_path / "papers.csv"
    fields = ["id", "title", "summary", "abstract", "authors", "categories", "published"]
    rows = [
        ["0001", " A\n title ", "", "Two\u00a0words", "['First Author', 'Second Author']", "cs.IR", "8/1/93"],
        ["0002", "NA", "Three\tmore\u001cwords", "unused", "One Author", "cs.IR", "8/2/1993"],
        ["0001", "Duplicate", "Two words", "", "One Author", "cs.IR", "8/1/93"],
        ["0003", "Invalid date", "Summary", "", "One Author", "cs.IR", "invalid"],
        ["0004", "Blank summary", " \t ", "Summary", "One Author", "cs.IR", "8/1/93"],
    ]
    with source.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)

    target = tmp_path / "out.jsonl"
    stats = preprocess(source, target)
    expected = [normalize(dict(zip(fields, row))) for row in rows[:2]]
    assert [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()] == expected
    assert [paper["id"] for paper in expected] == ["0001", "0002"]
    assert [paper["summary_word_count"] for paper in expected] == [2, 3]
    assert [stats[key] for key in ("input", "valid_unique", "duplicates", "invalid", "output")] == [5, 2, 1, 2, 2]
    assert json.loads(target.with_suffix(".manifest.json").read_text(encoding="utf-8")) == stats
    errors = target.with_suffix(".errors.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["line"] for line in errors] == [5, 6]


def test_bulk_retries_only_transient_failures(monkeypatch):
    monkeypatch.setattr("data_pipeline.src.index.time.sleep", lambda _: None)
    calls = []
    def handler(request):
        lines = request.content.decode().splitlines()
        ids = [json.loads(lines[i])["index"]["_id"] for i in range(0, len(lines), 2)]
        calls.append(ids)
        return httpx.Response(200, json={"items": [{"index": {"status": (429 if p == "retry" and len(calls) == 1 else 400 if p == "bad" else 201)}} for p in ids]})
    with httpx.Client(base_url="http://test", transport=httpx.MockTransport(handler)) as client:
        count, errors = bulk_batch(client, "test", [{"id": i} for i in ["ok", "retry", "bad"]])
    assert count == 2 and len(errors) == 1 and errors[0]["id"] == "bad"
    assert calls == [["ok", "retry", "bad"], ["retry"]]


def test_exhausted_bulk_retry_is_failure(monkeypatch):
    monkeypatch.setattr("data_pipeline.src.index.time.sleep", lambda _: None)
    with httpx.Client(base_url="http://test", transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"items": [{"index": {"status": 429}}]}))) as client:
        count, errors = bulk_batch(client, "test", [{"id": "a"}], retries=1)
    assert count == 0 and len(errors) == 1
