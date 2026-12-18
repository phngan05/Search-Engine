# Cloud deployment guide

This project runs as three separately managed services:

```text
Browser -> Vercel (Next.js /api proxy) -> Render (FastAPI) -> Elastic Cloud (Elasticsearch)
                                                               -> Kibana
```

The browser only calls the Next.js `/api` routes. `API_URL` is used by the
Next.js server to forward those requests to Render; do not expose the
Elasticsearch endpoint or its API key in frontend code. Elasticsearch and
Kibana are provided by Elastic Cloud, not by the local Docker Compose cluster.

## 1. Before you start

- Push this repository to a Git provider connected to Vercel and Render.
- Create accounts/deployments in Vercel, Render, and Elastic Cloud.
- Have the full corpus ready as `data/processed/arxiv_clean.jsonl`, or follow
  [Prepare and index the corpus](#4-prepare-and-index-the-corpus) to create it.
- Use an Elasticsearch 8.x deployment compatible with the project's
  `elasticsearch==8.19.3` Python client.
- Keep API keys in the provider's environment-variable settings or a local,
  ignored `.env` file. Never commit `.env`, paste credentials into source code,
  or add an API key to a `NEXT_PUBLIC_*` variable.

<<<<<<< HEAD
For the Render service, set **Root Directory** to `backend`. Render then uses
`backend/` as the Docker build context, where both `Dockerfile` and the
backend-specific `requirements.txt` are located.
=======
The repository root is the directory containing `requirements.txt`,
`docker-compose.yml`, `backend/`, and `frontend/`. Render must build from that
root because `backend/Dockerfile` copies files from both the root and
`backend/`.
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba

## 2. Create the Elastic Cloud deployment and API keys

1. In Elastic Cloud, create an Elasticsearch deployment and wait until both
   Elasticsearch and Kibana report healthy.
2. Copy the **Elasticsearch endpoint** (an `https://` URL) and **Kibana
   endpoint** from the deployment page. Configure the Elasticsearch endpoint,
   not a Cloud ID, in `ELASTICSEARCH_URL`.
3. If the deployment has an IP filter, allow the Render service's outbound
   addresses and the machine or runner that will perform the initial index.
   Render's outbound addresses depend on its service/plan. Do not disable
   authentication to work around connectivity problems.
4. In Kibana, open **Management / Dev Tools** and create a restricted API key
   for the Render application:

   ```http
   POST /_security/api_key
   {
     "name": "paper-atlas-render",
     "role_descriptors": {
       "paper_atlas_read": {
         "cluster": [],
         "indices": [
           {
<<<<<<< HEAD
             "names": ["paper-real-v1"],
=======
             "names": ["papers-v1"],
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
             "privileges": ["read", "view_index_metadata"]
           }
         ]
       }
     }
   }
   ```

5. Create a separate key for the one-time ingestion job. It needs permission to
   create the index, bulk-index documents, refresh, and count documents:

   ```http
   POST /_security/api_key
   {
     "name": "paper-atlas-ingest",
     "role_descriptors": {
       "paper_atlas_ingest": {
         "cluster": [],
         "indices": [
           {
<<<<<<< HEAD
             "names": ["paper-real-v1"],
=======
             "names": ["papers-v1"],
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
             "privileges": [
               "create_index",
               "index",
               "maintenance",
               "read",
               "view_index_metadata"
             ]
           }
         ]
       }
     }
   }
   ```

   The user creating keys must have permission to create API keys. Copy the
   response's `encoded` value for each key when it is returned; the application
   expects that encoded value, not the separate `id` and `api_key` fields.
   Store the Render key only in Render, and the ingest key only in the local
   environment used for indexing. Rotate or revoke keys in Kibana if exposed.

## 3. Prepare the local environment

<<<<<<< HEAD
From the repository root, copy [.env.example](./.env.example) to `.env` and fill
in the Elasticsearch endpoint, index name, and the **ingestion** API key:

```powershell
Copy-Item .\.env.example .\.env
=======
From the repository root, copy [env.example](./env.example) to `.env` and fill
in the Elasticsearch endpoint, index name, and the **ingestion** API key:

```powershell
Copy-Item .\env.example .\.env
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
```

Set these values in `.env` before running the indexer:

```dotenv
ELASTICSEARCH_URL=https://your-deployment.es.region.cloud.es.io
ELASTICSEARCH_API_KEY=your_encoded_ingest_api_key
<<<<<<< HEAD
ELASTICSEARCH_INDEX=paper-real-v1
=======
ELASTICSEARCH_INDEX=papers-v1
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
SEARCH_MODE=elasticsearch
```

`.env` is ignored by Git. The backend settings and data indexer load it from the
<<<<<<< HEAD
repository root. `.env.example` contains placeholders only; it is not loaded
=======
repository root. `env.example` contains placeholders only; it is not loaded
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
automatically by Vercel or Render.

## 4. Prepare and index the corpus

If `data/processed/arxiv_clean.jsonl` already exists and contains the desired
corpus, skip to the indexing command. Otherwise, install Python dependencies
and download/normalize the source dataset:

```powershell
python -m pip install -r requirements.txt
python -m data_pipeline.src.download
python -m data_pipeline.src.preprocess .\data\raw\arXiv_scientific_dataset.csv .\data\processed\arxiv_clean.jsonl
```

The download step may require Kaggle credentials for the dataset account. Check
the printed download path and use the actual CSV path if its filename differs.
Review `arxiv_clean.manifest.json` and `arxiv_clean.errors.jsonl` before
indexing; the manifest records how many records were read, rejected, and
written.

Run the indexer from the repository root. It creates the index with the
project's analyzer and mapping, then streams the JSONL records in batches:

```powershell
python -m data_pipeline.src.index .\data\processed\arxiv_clean.jsonl --index paper-real-v1
```

Because `.env` is read by the indexer's settings, the command uses the
ingestion API key configured there. This deployment uses `paper-real-v1`
consistently. If that index already exists, verify that it has the intended
mapping before loading data; the indexer does not replace an existing mapping.
Do not use `--recreate` against a live index because it deletes the index
before loading it again.

In Kibana **Dev Tools**, verify the index and document count:

```http
<<<<<<< HEAD
GET paper-real-v1/_count
GET paper-real-v1/_mapping
=======
GET papers-v1/_count
GET papers-v1/_mapping
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
```

The count should match `output` in `data/processed/arxiv_clean.manifest.json`
when the complete cleaned corpus was indexed. If the index already existed,
check `arxiv_clean.index-manifest.json` for `failed: 0` and a matching
`index_count`. Do not deploy the API until the intended index exists; `/health`
checks Elasticsearch and the configured index.

### Optional: import the Kibana dashboard

Open Kibana for this Elastic Cloud deployment, go to **Stack Management /
Saved Objects**, choose **Import**, and select
`elasticsearch/kibana/dashboard.ndjson`. Confirm the imported saved objects and
open the dashboard. The dashboard is optional for API/frontend operation.

## 5. Deploy the FastAPI backend to Render

Create a **Web Service** in Render and connect this repository:

1. Choose the branch to deploy and select the **Docker** runtime.
<<<<<<< HEAD
2. Set **Root Directory** to `backend`.
3. Set **Dockerfile Path** to `Dockerfile`.
=======
2. Leave **Root Directory** empty (repository root).
3. Set **Dockerfile Path** to `backend/Dockerfile`.
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
4. Set the health check path to `/health`.
5. Add the environment variables below in Render. Use the **read-only**
   `paper-atlas-render` key, not the ingestion key:

   | Variable | Value |
   | --- | --- |
   | `ELASTICSEARCH_URL` | Elastic Cloud Elasticsearch endpoint (`https://...`) |
   | `ELASTICSEARCH_API_KEY` | Encoded read-only API key |
<<<<<<< HEAD
   | `ELASTICSEARCH_INDEX` | The index loaded in the previous step: `paper-real-v1` |
=======
   | `ELASTICSEARCH_INDEX` | The index loaded in the previous step, e.g. `papers-v1` |
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
   | `SEARCH_MODE` | `elasticsearch` |
   | `CORS_ORIGINS` | Your Vercel production origin, e.g. `https://your-project.vercel.app` |

   `CORS_ORIGINS` accepts a comma-separated list of origins, with no path or
   trailing slash. Add a Vercel preview origin only if needed. The standard
   frontend calls the Render API through its same-origin Next.js proxy, so
   browsers do not directly call Render.
6. Create the service and wait for the deployment to finish. Render supplies
   `PORT`; the Docker command uses it automatically and defaults to `8000`
   for local runs.
7. Copy the public Render service URL (for example
   `https://paper-atlas-api.onrender.com`) for the Vercel configuration.

Verify the service by opening `https://<render-service>/health`. It should
return HTTP 200 with `"status":"ok"` and `"mode":"elasticsearch"`. A 503 means
the backend cannot reach the configured Elasticsearch endpoint or index. Use
Render logs and Elastic Cloud network/security settings to diagnose it; do not
print or share the API key.

## 6. Deploy the Next.js frontend to Vercel

1. Import the repository in Vercel.
2. Set **Root Directory** to `frontend`. Keep the detected Next.js framework
   and default build/install commands (`npm run build` / `npm install` or
   Vercel's lockfile-selected equivalent).
3. Add this environment variable for **Production** and any Preview
   environments that should use the deployed API:

   | Variable | Value |
   | --- | --- |
   | `API_URL` | Public Render service URL, e.g. `https://paper-atlas-api.onrender.com` |

   Do not add a trailing slash. This is a server-side variable consumed by
   `frontend/app/api/[...path]/route.ts`; do not name it `NEXT_PUBLIC_API_URL`.
4. Deploy. Attach a custom domain if desired and wait for its DNS/SSL setup.
5. If the frontend uses a custom domain or the Vercel URL changes, update
   Render's `CORS_ORIGINS` to the exact frontend origin. Redeploy/restart the
   Render service after changing its variables.

## 7. Smoke-test the deployed system

Replace `<vercel-domain>` with the deployed Vercel hostname and check:

- `https://<vercel-domain>/` loads the search UI.
- `https://<vercel-domain>/api/health` returns the API health response.
- `https://<vercel-domain>/api/categories` returns categories and a nonzero
  corpus count.
- `https://<vercel-domain>/api/search?q=machine%20learning` returns search
  results.
- Search suggestions and a paper detail page work from the UI.

The API proxy intentionally allows only the documented API routes. The
Elasticsearch URL and credentials must remain server-side.

## 8. Environment variable reference

| Variable | Required where | Purpose |
| --- | --- | --- |
| `ELASTICSEARCH_URL` | Render and local indexer | HTTPS endpoint for Elasticsearch Cloud |
| `ELASTICSEARCH_API_KEY` | Render and local indexer | Encoded API key; use a read-only key on Render and an ingest key locally |
<<<<<<< HEAD
| `ELASTICSEARCH_INDEX` | Render and local indexer | Index to query or load: `paper-real-v1` |
=======
| `ELASTICSEARCH_INDEX` | Render and local indexer | Index to query or load; default is `papers-v1` |
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
| `SEARCH_MODE` | Render | Set to `elasticsearch`; `demo` is only for local fixture mode |
| `CORS_ORIGINS` | Render | Comma-separated allowed browser origins |
| `API_URL` | Vercel | Render URL used by the server-side Next.js proxy |

Optional backend settings such as `REQUEST_TIMEOUT` and
`ELASTICSEARCH_MAX_RETRIES` have code defaults. `DEMO_DATA_PATH` is only
relevant when running the fixture-based demo mode. `TEST_ELASTICSEARCH_URL` is
for the optional integration tests and is not required in production.

## 9. Troubleshooting and operational notes

- **Render `/health` is 503:** confirm that the index name matches, the index
  exists, the key has `read` and `view_index_metadata`, and Elastic Cloud
  permits Render's outbound traffic.
- **Indexing returns 401/403:** use the encoded ingest key and confirm it has
  `create_index`, `index`, `maintenance`, `read`, and `view_index_metadata`
  privileges for the configured index.
- **Vercel `/api/*` returns 503:** confirm `API_URL` is set in the active Vercel
  environment, points to the Render service root, and has no trailing slash.
<<<<<<< HEAD
- **Render deploy cannot bind its port:** ensure the service uses
  `backend/Dockerfile` with **Root Directory** set to `backend`; it binds
  Uvicorn to Render's `PORT`.
=======
- **Render deploy cannot bind its port:** ensure the service uses the current
  `backend/Dockerfile`, which binds Uvicorn to Render's `PORT`.
>>>>>>> 6a4632ceee6680366110b206849fc69d66c123ba
- **First request is slow:** a Render plan that sleeps while idle may have a
  cold-start delay. Choose an always-on plan if the application requires
  predictable response latency.
- **Data is missing:** inspect the preprocessing and indexing manifests. An
  HTTP-successful bulk request is not sufficient if `failed` is nonzero.
- **Cloud costs/limits:** estimate storage, memory, and request needs before
  loading the full corpus. Choose appropriate Elastic Cloud and Render plans,
  and monitor usage after launch.

The local `docker-compose.yml` remains useful for development, but its
three-node Elasticsearch cluster has security disabled and is bound to
localhost. Do not expose that Compose configuration to the public internet as a
production substitute for Elastic Cloud.
