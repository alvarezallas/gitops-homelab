FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git postgresql-client && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
COPY requirements.lock .
RUN pip install -r requirements.lock
COPY app.py .
COPY history_store.py .
COPY chat_queue.py .
COPY document_paths.py .
COPY corpus_policy.py .
COPY backup.py .
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
