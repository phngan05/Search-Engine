FROM python:3.12-slim
WORKDIR /workspace
COPY backend/requirements-lock.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY backend ./backend
COPY data_pipeline ./data_pipeline
COPY elasticsearch ./elasticsearch
COPY data ./data
COPY elasticsearch/kibana ./kibana
ENTRYPOINT ["python", "-m"]
CMD ["data_pipeline.src.index", "data/sample.jsonl"]
