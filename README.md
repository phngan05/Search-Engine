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
│   └── make_fixture_labels.py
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

Install the project dependencies (single root `requirements.txt`) and normalize the downloaded CSV dataset into validated JSONL records:

```bash
pip install -r requirements.txt
python -m data_pipeline.src.download
python -m data_pipeline.src.preprocess data/raw/arXiv_scientific_dataset.csv data/processed/arxiv_clean.jsonl
```

#### Create Index Schema and Ingest Data

Recreate the configured index with its mapping and bulk load the processed records:

```bash
python -m data_pipeline.src.index data/processed/arxiv_clean.jsonl --recreate
```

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