# Pipeline Service

Unified pipeline service that orchestrates all document processing services.

## Quick Start

```bash
# Activate your venv (already has all dependencies)
cd app/pipeline_service
python main.py
```

The service will start on `http://localhost:8082`

## What It Does

1. **Imports directly from services:**
   - Storage: `bucket.py`, `object.py`
   - Chunk: `chunk_builder.py`
   - Embedding: `embedder.py`, `opensearch_client.py`

2. **OCR via subprocess** (Python 3.10 isolation):
   - Calls `ocr_service/main.py` with its own venv
   - Avoids version conflicts with other services

3. **Auto-creates buckets:**
   - `docs` - for original documents
   - `chunks` - for chunk JSON files

## API Endpoints

- `GET /health` - Health check
- `POST /pipeline/ocr` - Step 1: Upload + OCR → Return text for review
- `POST /pipeline/confirm` - Step 2: Confirm → Chunk → Upload → Index
- `POST /pipeline/query` - Query documents

## Files

- `main.py` - FastAPI service with all pipeline logic
- `launcher.py` - Script to start all services together
- `requirements.txt` - Python dependencies (for reference, your venv already has them)
