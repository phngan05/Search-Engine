# arXiv Search Engine

A high-performance, full-text search engine built specifically for scientific research papers on arXiv. This system leverages PySpark for scalable data preprocessing and automated ETL pipelines, Elasticsearch & Lucene for advanced full-text search, BM25 scoring, and domain-specific text analysis, FastAPI for the backend service, and Next.js for the modern frontend user interface.

---

## Objectives

- **Scalable Data Pipeline:** Process, clean, and enrich large volumes of metadata from arXiv scientific papers using PySpark and Pandas.
- **Advanced Text Processing:** Tailor Elasticsearch analyzers to handle scientific notation, LaTeX formulas, scientific stop-words, and domain-specific AI/CS acronyms/synonyms.
- **Optimized Search & Retrieval:** Implement BM25 relevance scoring, multi-field matching, phrase queries, fuzzy matching, dynamic date/category filtering, auto-completion, and similarity recommendations ("More Like This").
- **End-to-End System:** Deliver a production-ready application architecture containerized with Docker and Docker Compose.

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
├── .github/
│   └── workflows/
│       └── ci.yml
├── data/
│   ├── raw/
│   └── processed/
├── data_pipeline/
│   ├── notebooks/
│   ├── src/
│   │   ├── __init__.py
│   │   ├── preprocess.py
│   │   └── indexer.py
│   ├── requirements.txt
│   └── Dockerfile
├── elasticsearch/
│   ├── mappings/
│   │   └── paper_index.json 
│   └── kibana/
│       └── dashboards.json
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py 
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── es_client.py
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── endpoints/
│   │   │       │   ├── search.py
│   │   │       │   └── papers.py
│   │   │       └── router.py
│   │   ├── schemas/
│   │   │   └── paper.py
│   │   └── services/
│   │       └── search_service.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── components/
│   ├── app/
│   ├── services/
│   │   └── api.ts
│   └── styles/
│   ├── package.json
│   └── Dockerfile
├── docs/
│   ├── images/
│   ├── architecture_diagram.png 
│   └── report.pdf
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

---

## Installation & Setup

### Prerequisites

- Docker and Docker Compose
- Python 3.10+
- Node.js 18+ & npm

### 1. Clone the Repository

```bash
git clone <repository-url>
cd arxiv-search-engine
```

### 2. Infrastructure Setup (Elasticsearch & Kibana)

Start the Elasticsearch cluster and Kibana containers:

```bash
docker compose up -d
```

### 3. Data Pipeline & Indexing

#### Process Raw Dataset

Run the PySpark data cleaning pipeline to generate preprocessed NDJSON files:

```bash
python data_pipeline/src/preprocess.py --input data/raw/arxiv_papers.csv --output data/processed --sample-frac 0.2
```

#### Create Index Schema and Ingest Data

Create the Elasticsearch index mapping and bulk load processed paper records:

```bash
python data_pipeline/src/indexer.py --file data/processed/arxiv_clean.ndjson --recreate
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
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API documentation will be available at `http://localhost:8000/docs`.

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