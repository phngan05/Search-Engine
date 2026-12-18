"""Validated streaming bulk ingestion; retries transient item failures and exits nonzero on any loss."""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx

from backend.app.core.config import Settings
from backend.app.schemas.paper import Paper


TRANSIENT = {429, 502, 503, 504}


def bulk_batch(client, index, papers, retries=4):
    pending = papers
    succeeded = 0
    failures = []
    for attempt in range(retries + 1):
        payload = "".join(json.dumps({"index": {"_index": index, "_id": p["id"]}}) + "\n" + json.dumps(p) + "\n" for p in pending)
        try:
            response = client.post("/_bulk", content=payload.encode(), headers={"Content-Type": "application/x-ndjson"})
            if response.status_code in TRANSIENT and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            response.raise_for_status()
            items = response.json()["items"]
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            failures.extend({"id": p["id"], "error": str(exc)} for p in pending)
            break
        if len(items) != len(pending):
            raise RuntimeError("Bulk response item count mismatch")
        retry = []
        for paper, item in zip(pending, items):
            detail = item["index"]
            if 200 <= detail["status"] < 300:
                succeeded += 1
            elif detail["status"] in TRANSIENT and attempt < retries:
                retry.append(paper)
            else:
                failures.append({"id": paper["id"], "error": detail.get("error", detail["status"])})
        if not retry:
            break
        pending = retry
        time.sleep(2 ** attempt)
    return succeeded, failures


def ingest(path, url, index, batch_size=500, recreate=False, api_key=None):
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    mapping = Path(__file__).resolve().parents[2] / "elasticsearch" / "mappings" / "paper_index.json"
    stats = {"input": 0, "succeeded": 0, "failed": 0, "index": index}
    failures = []
    headers = {"Authorization": f"ApiKey {api_key}"} if api_key else None
    with httpx.Client(base_url=url, timeout=60, headers=headers) as client:
        exists = client.head(f"/{index}")
        if exists.status_code != 404:
            exists.raise_for_status()
            if recreate:
                client.delete(f"/{index}").raise_for_status()
        if exists.status_code == 404 or recreate:
            client.put(f"/{index}", json=json.loads(mapping.read_text(encoding="utf-8"))).raise_for_status()
        batch = []
        with Path(path).open(encoding="utf-8-sig") as source:
            for number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                stats["input"] += 1
                try:
                    batch.append(Paper.model_validate_json(line).model_dump(mode="json"))
                except ValueError as exc:
                    failures.append({"line": number, "error": str(exc)})
                if len(batch) >= batch_size:
                    count, errors = bulk_batch(client, index, batch)
                    stats["succeeded"] += count
                    failures.extend(errors)
                    batch = []
                    if stats["succeeded"] and stats["succeeded"] % 10000 == 0:
                        print(json.dumps({"stage": "indexing", "read": stats["input"], "succeeded": stats["succeeded"], "failed": len(failures)}), file=sys.stderr, flush=True)
            if batch:
                count, errors = bulk_batch(client, index, batch)
                stats["succeeded"] += count
                failures.extend(errors)
        client.post(f"/{index}/_refresh").raise_for_status()
        stats["index_count"] = client.get(f"/{index}/_count").json()["count"]
    stats["failed"] = len(failures)
    Path(path).with_suffix(".index-errors.json").write_text(json.dumps(failures, indent=2), encoding="utf-8")
    Path(path).with_suffix(".index-manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats


def main():
    settings = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--url", default=settings.elasticsearch_url)
    parser.add_argument("--index", default=settings.elasticsearch_index)
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--recreate", action="store_true")
    args = parser.parse_args()
    api_key = settings.elasticsearch_api_key.get_secret_value() if settings.elasticsearch_api_key else None
    stats = ingest(args.input, args.url, args.index, args.batch_size, args.recreate, api_key)
    print(json.dumps(stats, indent=2))
    if stats["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
