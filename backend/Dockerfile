FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-hin \
    tesseract-ocr-ben \
    tesseract-ocr-tam \
    tesseract-ocr-tel \
    tesseract-ocr-mar \
    tesseract-ocr-guj \
    tesseract-ocr-kan \
    tesseract-ocr-mal \
    tesseract-ocr-pan \
    tesseract-ocr-ori \
    poppler-utils \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root application user
RUN groupadd --system shieldx && useradd --system --gid shieldx --home /app shieldx

WORKDIR /app
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r /app/requirements.txt

COPY backend /app
COPY frontend /app/frontend
COPY scripts /app/scripts

RUN mkdir -p /app/storage /app/models /app/backups /data/storage /data/models /data/backups \
    && chown -R shieldx:shieldx /app /data
USER shieldx

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD sh -c 'curl -fsS http://127.0.0.1:${PORT:-8000}/api/v1/health || exit 1'

CMD ["sh", "-c", "mkdir -p \"${STORAGE_DIR:-/app/storage}\" \"${MODELS_DIR:-/app/models}\" \"${BACKUPS_DIR:-/app/backups}\" && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
