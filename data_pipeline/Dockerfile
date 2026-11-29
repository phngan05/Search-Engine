FROM python:3.12-slim
WORKDIR /workspace
COPY backend/requirements*.txt ./backend/
COPY data_pipeline/requirements.txt ./data_pipeline/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements-lock.txt -r data_pipeline/requirements.txt
COPY backend ./backend
COPY data_pipeline ./data_pipeline
COPY elasticsearch ./elasticsearch
COPY data ./data
COPY kibana ./kibana
ENTRYPOINT ["python", "-m"]
CMD ["data_pipeline.indexer", "data/sample.jsonl"]
