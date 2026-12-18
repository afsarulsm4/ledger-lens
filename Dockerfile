FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/ .
RUN npm ci && npm run build
FROM python:3.11-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
COPY local.txt requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py excel.py semantic.py pipeline.py prompt.txt schema.sql ./
COPY --from=ui /ui/dist frontend/dist
RUN useradd -m runner && mkdir data && chown runner data
USER runner
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
