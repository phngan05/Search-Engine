"""Streaming JSONL/CSV normalization with disk-backed deduplication and reservoir sampling."""
import argparse
import ast
import csv
import hashlib
import json
import random
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from email.utils import parsedate_to_datetime
from itertools import batched
from pathlib import Path

import pandas as pd

from backend.app.core.config import CATEGORY_NAMES
from backend.app.schemas.paper import Paper


def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def parse_date(value):
    value = clean(value)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        # This Kaggle export uses US month/day/year, including two-digit years.
        for pattern in ("%m/%d/%y", "%m/%d/%Y"):
            try:
                return datetime.strptime(value, pattern).date()
            except ValueError:
                pass
        try:
            return parsedate_to_datetime(value).date()
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid date: {value}") from exc


def normalize(raw, *, cleaned_text=None):
    versions = raw.get("versions") or []
    published = raw.get("published_date") or raw.get("published") or (versions[0].get("created") if versions else None)
    updated = raw.get("updated_date") or raw.get("update_date") or raw.get("updated") or (versions[-1].get("created") if versions else None) or published
    codes = raw.get("category_code") or raw.get("categories") or raw.get("category")
    if isinstance(codes, str):
        codes = re.split(r"[\s,;]+", codes.strip())
    codes = list(dict.fromkeys(clean(c) for c in (codes or []) if clean(c)))
    if not codes:
        raise ValueError("Missing category code")
    parsed = raw.get("authors_parsed")
    authors = raw.get("authors")
    if isinstance(authors, str) and authors.strip().startswith("["):
        try:
            authors = ast.literal_eval(authors)
        except (ValueError, SyntaxError) as exc:
            raise ValueError("Invalid serialized author list") from exc
        if not isinstance(authors, list) or any(not isinstance(author, str) for author in authors):
            raise ValueError("Expected a list of author names")
    author_list = authors if isinstance(authors, list) else None
    if isinstance(authors, list):
        authors = ", ".join(clean(a) for a in authors)
    if parsed:
        first_author = clean(" ".join(str(s) for s in [parsed[0][1], parsed[0][0]] if s))
        authors = authors or ", ".join(clean(" ".join(str(s) for s in [a[1], a[0]] if s)) for a in parsed)
    else:
        first_author = clean(author_list[0]) if author_list else clean(raw.get("first_author")) or re.split(r",|;|\s+and\s+", clean(authors))[0]
        if first_author.startswith(("'", '"')):
            try:
                decoded_author = ast.literal_eval(first_author)
                if isinstance(decoded_author, str):
                    first_author = clean(decoded_author)
            except (ValueError, SyntaxError):
                pass
    if cleaned_text is None:
        title = clean(raw.get("title"))
        summary = clean(raw.get("summary") or raw.get("abstract"))
        summary_word_count = len(summary.split())
    else:
        title, summary, summary_word_count = cleaned_text
    category = clean(raw.get("category")) if isinstance(raw.get("category"), str) and (raw.get("category_code") or raw.get("categories")) else ""
    if not category or category in codes:
        category = " · ".join(CATEGORY_NAMES.get(c, c) for c in codes)
    return Paper(
        id=clean(raw.get("id")), title=title,
        category=category, category_code=codes,
        published_date=parse_date(published), updated_date=parse_date(updated),
        authors=clean(authors), first_author=first_author, summary=summary,
        summary_word_count=summary_word_count,
    ).model_dump(mode="json")


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        if path.suffix.lower() == ".csv":
            yield from enumerate(csv.DictReader(source), 2)
        else:
            for number, line in enumerate(source, 1):
                if line.strip():
                    try:
                        yield number, json.loads(line)
                    except json.JSONDecodeError:
                        yield number, None


def prepared_records(path):
    if path.suffix.lower() != ".csv":
        for number, raw in records(path):
            yield number, raw, None
        return

    # Retain DictReader's CSV and record-number semantics while cleaning in batches.
    for batch in batched(records(path), 4096):
        text = pd.DataFrame(
            [(raw.get("title") or "", raw.get("summary") or raw.get("abstract") or "")
             for _, raw in batch],
            columns=["title", "summary"],
            dtype=object,
        )
        for field in text.columns:
            text[field] = text[field].str.replace(r"\s+", " ", regex=True).str.strip()
        text["summary_word_count"] = text["summary"].str.count(r"\S+")
        for (number, raw), cleaned_text in zip(batch, text.itertuples(index=False, name=None), strict=True):
            yield number, raw, cleaned_text


def preprocess(source: Path, target: Path, sample_size: int | None = None, seed=261):
    if sample_size is not None and sample_size < 1:
        raise ValueError("sample_size must be positive")
    if source.resolve() == target.resolve():
        raise ValueError("Input and output must differ")
    target.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    reservoir = []
    stats = {"input": 0, "valid_unique": 0, "duplicates": 0, "invalid": 0, "output": 0, "seed": seed, "sample_size": sample_size}
    rejected = target.with_suffix(".errors.jsonl")
    # SQLite keeps the ID set off the Python heap for multi-million-record sources.
    with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(str(Path(tmp) / "seen.db"))) as db, target.open("w", encoding="utf-8") as out, rejected.open("w", encoding="utf-8") as errors:
        db.execute("CREATE TABLE seen (id TEXT PRIMARY KEY)")
        for line, raw, cleaned_text in prepared_records(source):
            stats["input"] += 1
            try:
                if not isinstance(raw, dict):
                    raise ValueError("Expected a JSON object")
                paper = normalize(raw, cleaned_text=cleaned_text)
            except (ValueError, TypeError, IndexError, KeyError) as exc:
                stats["invalid"] += 1
                errors.write(json.dumps({"line": line, "error": str(exc)}, ensure_ascii=False) + "\n")
                continue
            cursor = db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (paper["id"],))
            if cursor.rowcount == 0:
                stats["duplicates"] += 1
                continue
            stats["valid_unique"] += 1
            if sample_size is None:
                out.write(json.dumps(paper, ensure_ascii=False) + "\n")
                stats["output"] += 1
            elif len(reservoir) < sample_size:
                reservoir.append(paper)
            else:
                position = rng.randrange(stats["valid_unique"])
                if position < sample_size:
                    reservoir[position] = paper
        if sample_size is not None:
            for paper in sorted(reservoir, key=lambda p: p["id"]):
                out.write(json.dumps(paper, ensure_ascii=False) + "\n")
            stats["output"] = len(reservoir)
    digest = hashlib.sha256()
    with source.open("rb") as binary:
        for chunk in iter(lambda: binary.read(1024 * 1024), b""):
            digest.update(chunk)
    stats.update(source=str(source), source_sha256=digest.hexdigest(), output_path=str(target))
    target.with_suffix(".manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sample-size", type=int)
    parser.add_argument("--seed", type=int, default=261)
    args = parser.parse_args()
    print(json.dumps(preprocess(args.input, args.output, args.sample_size, args.seed), indent=2))


if __name__ == "__main__":
    main()
