FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements-lock.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY data/sample.jsonl ./data/sample.jsonl
ENV DEMO_DATA_PATH=/app/data/sample.jsonl
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
