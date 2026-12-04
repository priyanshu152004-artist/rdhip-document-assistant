FROM python:3.12-slim

# OCR (Tesseract with English + Hindi) and PDF rasterising (Poppler)
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin poppler-utils fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the local embedding model into the image so the app works offline
ENV FASTEMBED_CACHE_PATH=/models
ARG EMBED_MODEL=BAAI/bge-small-en-v1.5
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='${EMBED_MODEL}', cache_dir='/models')" \
 || echo "WARNING: embedding model not downloaded; the app will fall back to the hashing embedder"

COPY . .
RUN test -f seed/manifest.json || python seed/generate_corpus.py

# Index the sample documents now (OCR included), so the container starts ready
# even on hosts whose disk is wiped on every restart.
ARG EMBEDDER=fastembed
RUN EMBEDDER=${EMBEDDER} python scripts/build_index.py /app/prebuilt

ENV DATA_DIR=/data PYTHONUNBUFFERED=1 PREBUILT_DB=/app/prebuilt/rag.db
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8000'))"
# PORT is set by hosts such as Render; 8000 locally
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
