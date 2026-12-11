# arXiv Search Engine

A high-performance, full-text search engine built specifically for scientific research papers on arXiv. This system uses a streaming Python data pipeline for scalable preprocessing and automated ETL, Elasticsearch & Lucene for advanced full-text search, BM25 scoring, and domain-specific text analysis, FastAPI for the backend service, and Next.js for the modern frontend user interface.

---

## Objectives

- **Scalable Data Pipeline:** Stream, clean, and enrich arXiv scientific paper metadata from CSV and JSONL sources.
- **Advanced Text Processing:** Tailor Elasticsearch analyzers to handle scientific notation, LaTeX formulas, scientific stop-words, and domain-specific AI/CS acronyms/synonyms.
- **Optimized Search & Retrieval:** Provide BM25 relevance scoring, multi-field matching, fuzzy matching, date/category/abstract-length filtering, and autocomplete suggestions.
- **End-to-End System:** Deliver a full-stack application architecture containerized with Docker and Docker Compose.

---

## Dataset

This project utilizes the **arXiv Scientific Research Papers Dataset** available on Kaggle.

- **Source:** [Kaggle - arXiv Scientific Research Papers Dataset](https://www.kaggle.com/datasets/sumitm004/arxiv-scientific-research-papers-dataset)

### Schema & Data Types

| Attribute | Expected Type | Description |
| :--- | :--- | :--- |
| `id` | String / Keyword | Unique arXiv paper identifier |
| `title` | Text | Title of the research paper |
| `category` | Text | Name/description of the research category |
| `category_code` | Keyword / Text | Specific category code (e.g., `cs.AI`, `cs.LG`) |
| `published_date` | Date | Initial publication date (`YYYY-MM-DD`) |
| `updated_date` | Date | Most recent update date (`YYYY-MM-DD`) |
| `authors` | Text | Full list of authors |
| `first_author` | Text | Primary / first author |
| `summary` | Text | Abstract/summary text of the paper |
| `summary_word_count` | Integer | Calculated word count of the summary |

---

## Repository Structure

```text
arxiv-search-engine/
├── data/
│   ├── raw/
│   ├── processed/
│   └── sample.jsonl
├── data_pipeline/
│   ├── notebooks/
│   ├── src/
│   │   ├── __init__.py
│   │   ├── download.py
│   │   ├── index.py
│   │   └── preprocess.py
│   └── Dockerfile
├── elasticsearch/
│   ├── mappings/
│   │   └── paper_index.json
│   └── kibana/
│       ├── dashboard.ndjson
│       ├── generate.py
│       └── setup.py
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── core/
│   │   │   └── config.py
│   │   ├── schemas/
│   │   │   └── paper.py
│   │   └── services/
│   │       ├── query.py
│   │       └── search.py
│   └── Dockerfile
├── frontend/
│   ├── app/
│   ├── components/
│   ├── lib/
│   ├── package.json
│   └── Dockerfile
├── evaluation/
│   ├── evaluate.py
│   ├── demo_snapshot.py
│   ├── make_fixture_labels.py
│   ├── queries.json
│   ├── relevance_labels.csv
│   └── results/benchmark_demo.json
├── .env.example
├── requirements.txt
├── .gitignore
├── docker-compose.yml
└── README.md
```

---

## Installation & Setup

### Prerequisites

- Docker and Docker Compose
- Python 3.10+
- Node.js 20.9+ & npm

### 1. Clone the Repository

```bash
git clone <repository-url>
cd arxiv-search-engine
```

### 2. Infrastructure Setup (Elasticsearch & Kibana)

Start the three-node Elasticsearch cluster and Kibana containers:

```bash
docker compose up -d
```

The cluster uses three master/data/ingest nodes with separate persistent volumes.
The paper index is configured with three primary shards and one replica, so
search and storage are distributed across nodes and a node can be lost without
losing an active shard copy. The API rotates requests across all three nodes and
tries another node when a node is unreachable. The ingestion pipeline uses
`es01` as its entry point; Elasticsearch distributes indexed documents across
the cluster.

Check cluster membership and health:

```bash
curl http://localhost:9200/_cat/nodes?v
curl http://localhost:9200/_cluster/health?pretty
```

Allow Docker at least 6 GB of memory for the Elasticsearch nodes, Kibana, and
application services. Elasticsearch security is disabled for this local
development setup; do not expose these ports to an untrusted network.

### 3. Data Pipeline & Indexing

#### Process Raw Dataset

Install the project dependencies and normalize the downloaded CSV into validated
JSONL. The CSV pipeline uses Pandas batches to clean titles and summaries and
count summary words. Use an unused output path to preserve existing results.

```bash
pip install -r requirements.txt
python -m data_pipeline.src.download
python -m data_pipeline.src.preprocess data/raw/arXiv_scientific_dataset.csv data/processed/arxiv_clean.jsonl
```

With the Elasticsearch cluster already healthy, the Compose tools profile can
run the same command using its mounted `data/` directory.

```bash
docker compose --profile tools run --rm --build pipeline data_pipeline.src.preprocess data/raw/arXiv_scientific_dataset.csv data/processed/arxiv_clean.jsonl
```

To explore the dataset, install `jupyterlab` and `matplotlib` in the same Python
environment and run `python -m jupyterlab` from the repository root. Open
[the EDA notebook](data_pipeline/notebooks/01_data_preprocessing.ipynb) and set
its CSV and JSONL paths if they differ from the commands above. Leave
`MEASURE_PREPROCESSING` disabled to reuse the existing JSONL and manifest.

#### Index the Full Dataset and Switch the Application to It

`docker compose up -d` alone only seeds the 30 demo papers into `papers-v1`.
Keep the demo index separate from the full index. First obtain and preprocess the
Kaggle CSV as above (or reuse your existing `data/processed/arxiv_clean.jsonl`).
The Compose service is named `pipeline` and its profile is `tools`.

From the repository root, start the cluster, verify that the target index is unused
(HTTP 404), and ingest the actual processed file:

```bash
docker compose up -d --wait es01 es02 es03
curl -I http://localhost:9200/papers-real-v1
docker compose --profile tools run --rm --build pipeline data_pipeline.src.index data/processed/arxiv_clean.jsonl --index papers-real-v1
curl -fsS http://localhost:9200/papers-real-v1/_count
```

**Only run the ingestion command if the HEAD request returns 404.** If the name
already exists, choose a new index name and use it consistently below; this avoids
mixing datasets. The pipeline writes its manifests to the mounted `data/` folder.
Check that `_count`, preprocessing manifest `output`, and indexing manifest
`succeeded` and `index_count` all agree (287,421 for the group's original dataset),
and that `failed` is zero. Do not use `--recreate` unless you intend to delete the
target index.

Then point both the API and Kibana at the full index. On Bash:

```bash
ELASTICSEARCH_INDEX=papers-real-v1 docker compose up -d --build
ELASTICSEARCH_INDEX=papers-real-v1 docker compose run --rm dashboard-init
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/categories
```

On Windows PowerShell, use:

```powershell
$env:ELASTICSEARCH_INDEX = "papers-real-v1"
docker compose up -d --build
docker compose run --rm dashboard-init
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/categories
```

The API must report `mode=elasticsearch` and `total_papers=287421` for the
original full dataset. If the downloaded dataset has changed, verify its manifest
and use the actual document count rather than assuming 287,421. Set the same
`ELASTICSEARCH_INDEX` in your `.env` (or shell) for later Compose commands.
The seed service still writes only to `papers-v1`; it does not pollute the full index.
Kibana is at http://localhost:5601. Set the dashboard time range to include the
publication dates if panels appear empty. The First authors panel aggregates
`first_author.raw`, matching the mapping. To regenerate the checked-in saved objects:

```bash
python elasticsearch/kibana/generate.py
```

The dashboard initializer regenerates the saved objects for the configured index
and imports with overwrite enabled, so changing the index does not require editing NDJSON manually.

---

### 4. Backend Service (FastAPI)

#### Set Up Virtual Environment

**Windows:**
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
```

#### Install Dependencies & Start API Server

```bash
pip install -r ../requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API documentation will be available at `http://localhost:8000/docs`.

#### Run Tests

From the repository root:

```bash
pip install -r requirements.txt
python -m pytest backend/tests data_pipeline/tests evaluation/tests
```

Set `TEST_ELASTICSEARCH_URL=http://localhost:9200` to also run the live Elasticsearch
integration test (it creates and deletes a disposable index).

#### Reproduce the Analyzer / Ranking Demo

With the cluster running and the full-corpus index loaded:

```bash
python -m evaluation.demo_snapshot --index papers-real-v1
```

It prints the `_analyze` token stream of both analyzers, the baseline-vs-boosted
Top-5 for `vision transformers`, and the fuzzy `transfomer` comparison before and
after tuning, then writes `evaluation/results/demo_snapshot.json`.

#### Independent Relevance Evaluation and Benchmark

Run from the repository root after installing `requirements.txt`. The benchmark
uses 20 explicit query intents in `evaluation/queries.json` and compares Baseline
and Boosted at K=10. The checked-in `evaluation/relevance_labels.csv` contains all
600 query/document pairs for the 30 synthetic demo papers. The grades were assigned
by an LLM reading the fixture titles and summaries **before querying the engine**
(`assessor=llm-content-review`), not by a human annotator and not from ranks:

- 0: does not substantively address the intent.
- 1: partially relevant (related method, task or component useful to the intent).
- 2: directly addresses the intent.

These judgments need human review before treating them as authoritative. They are
exhaustive only for the demo corpus. P@10 uses a fixed denominator of 10 even when
fewer results exist. Recall is only emitted for verified exhaustive judgments with
at least one relevant document; NDCG uses the ideal ranking over available labels.
The evaluator rejects incomplete grades, duplicate labels, pseudo-relevance
assessors and any unjudged retrieved top-K document.

**Smoke/fixture benchmark (30 papers).** Start the demo API in a separate terminal:

```bash
python -m uvicorn backend.app.main:app --port 8000
```

Set `SEARCH_MODE=demo` before running that command (`export SEARCH_MODE=demo` on
Bash or `$env:SEARCH_MODE = "demo"` on PowerShell). Alternatively use the actual
Elasticsearch demo index via Compose; in that case change `--expect-mode demo`
to `--expect-mode elasticsearch` and write to a different output file.

```bash
python -m evaluation.evaluate --expect-mode demo --expect-corpus-count 30 --complete-judgments --output evaluation/results/benchmark_demo.json --corpus-note "30 synthetic fixture papers" --hardware-note "Local FastAPI demo API"
```

The committed result `evaluation/results/benchmark_demo.json` was measured over
local HTTP on the supplied fixture (500 requests per ranking, concurrency 20,
50 warm-up requests per ranking, plus three priming passes). It is **not** a
Docker/Elasticsearch or full-corpus benchmark. The sandbox lacked the Elasticsearch
client, so an import-only guard was used outside the repository; the real demo
service and API handled all requests. `engine_latency_ms` is null in demo mode
because the demo service does not time an Elasticsearch engine.

**Full-corpus benchmark (original 287,421 papers).** Once the application is
using the full index (see step 3), first measure latency without requiring labels:

```bash
python -m evaluation.evaluate --expect-mode elasticsearch --expect-corpus-count 287421 --latency-only --output evaluation/results/benchmark_full_latency.json --corpus-note "Full arXiv corpus" --hardware-note "Docker three-node Elasticsearch cluster; record actual CPU and RAM"
```

To evaluate ranking quality independently, export the union of top 10 from both
ranking modes for every query. This writes at most 400 query/document pairs with
blank grades and no ranks or scores. The filename intentionally differs from the
demo labels; existing files are never overwritten.

```bash
python -m evaluation.make_fixture_labels --depth 10 --output evaluation/relevance_labels_full.csv
```

Review each row's `intent`, `title` and `summary`; enter 0/1/2 in `relevant`, the
actual annotator in `assessor` and a content-based explanation in `criterion`.
Do not use the ranks or scores as ground truth. Once all candidates are judged:

```bash
python -m evaluation.evaluate --labels evaluation/relevance_labels_full.csv --expect-mode elasticsearch --expect-corpus-count 287421 --output evaluation/results/benchmark_full.json --corpus-note "Full arXiv corpus; independently assessed pooled top 10" --hardware-note "Docker three-node Elasticsearch cluster; record actual CPU and RAM"
```

Full-corpus Recall@10 remains null because the pool is not an exhaustive set of
relevant papers. Pooled NDCG@10 is relative to the judged pool. If the index or
ranking changes, re-pool and assess any new documents before rerunning. The
benchmark saves the detected mode/count, SHA-256 hashes of inputs, actual warmup
count, assessor identifiers, per-query metrics, HTTP p50/p95/max, Elasticsearch
latency (only in Elasticsearch mode) and throughput. For latency-only runs all
quality metrics are null. Adjust the expected count and hardware note if needed.
Results and labels for the full corpus are not committed until actually measured
and assessed; do not copy the demo result into a full-corpus filename.

---

### 5. Frontend UI (Next.js)

```bash
cd frontend

# Install package dependencies
npm install

# Run development server
npm run dev
```

Open `http://localhost:3000` in your browser to access the search interface.
