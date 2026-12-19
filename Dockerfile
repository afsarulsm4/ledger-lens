FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/ .
RUN npm ci && npm run build
FROM python:3.11-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
# Build-only settings. Keep cached downloads outside the runtime image.
ARG PIP_DEFAULT_TIMEOUT=300
ARG PIP_RETRIES=10
ARG PIP_DISABLE_PIP_VERSION_CHECK=1
# The pip bundled with Python 3.11 may predate resumable downloads.
RUN \
    python -m pip install --upgrade "pip>=25.2,<27"
COPY local.txt requirements.txt ./
# CPU-only torch: the default Linux wheel pulls multi-GB CUDA/nvidia packages the app never uses.
RUN python -m pip install --resume-retries 10 torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
RUN \
    python -m pip install --resume-retries 10 -r requirements.txt && \
    python -m pip check
COPY app.py excel.py semantic.py pipeline.py prompt.txt schema.sql ./
COPY --from=ui /ui/dist frontend/dist
RUN useradd -m runner && mkdir data && chown runner data
USER runner
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
