# arXiv Search Engine

## Repository Structure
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

## Installation

### Clone the repository

```bash
git clone <repository-url>
cd <project-dir>
```

### Backend (FastAPI)
#### Create a virtual environment

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### Install dependencies

```bash
pip install -r requirements.txt
```

#### Run API
```bash
uvicorn app.main:app --reload 8000
```
---

### Frontend (NextJS)
```bash
npm install #install packages

npm run dev
```

