"""
main.py — FastAPI application
------------------------------
Exposes the indexation and query pipelines over HTTP.

Endpoints
---------
POST  /api/index/upload         Upload a document → OCR → return JSON for review
POST  /api/index/confirm        Accept corrected OCR JSON → chunk → embed → index
POST  /api/query                Query the archive → returns top-N results
GET   /api/document/{doc_id}    Stream the original file from Ceph
GET   /                         Serve the HTML interface

Run
---
    poetry run uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

import logging
import mimetypes
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from pipeline_index import upload_and_ocr, confirm_and_index
from pipeline_query import fetch_document, run_query

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Intelligent Archiving Platform",
    description="OCR → Chunk → Embed pipeline with hybrid semantic search",
    version="1.0.0",
)

_STATIC_DIR = Path(__file__).parent / "static"

# Serve static assets (CSS, JS, fonts if any) from /static
if _STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")


# ===========================================================================
# HTML — serve the single-page interface
# ===========================================================================

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root():
    """Serve the main HTML interface."""
    index_file = _STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="index.html not found in static/")
    return HTMLResponse(content=index_file.read_text(encoding="utf-8"))


# ===========================================================================
# Indexation endpoints
# ===========================================================================

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}


@app.post("/api/index/upload")
async def index_upload(file: UploadFile = File(...)) -> dict[str, Any]:
    """
    Step 1–2: Receive a document, save it to Ceph, run OCR.

    Returns the OCR JSON so the frontend can display it for human review.
    """
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported file type '{suffix}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=422, detail="Uploaded file is empty.")

    logger.info("Received file: %s  (%d bytes)", file.filename, len(file_bytes))

    try:
        result = upload_and_ocr(file_bytes=file_bytes, filename=file.filename or "document")
    except RuntimeError as exc:
        logger.error("upload_and_ocr failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        logger.exception("Unexpected error in upload_and_ocr")
        raise HTTPException(status_code=500, detail=f"Internal error: {exc}")

    return result  # { document_id, object_name, ocr_json }


class ConfirmRequest(BaseModel):
    document_id: str
    ocr_json:    dict


@app.post("/api/index/confirm")
async def index_confirm(body: ConfirmRequest) -> dict[str, Any]:
    """
    Step 4–5: Receive human-corrected OCR JSON, chunk it, embed and index.

    Returns { document_id, chunks_indexed }.
    """
    if not body.document_id:
        raise HTTPException(status_code=422, detail="document_id is required.")
    if not body.ocr_json:
        raise HTTPException(status_code=422, detail="ocr_json is required.")

    logger.info("Confirm & index request for document_id=%s", body.document_id)

    try:
        result = confirm_and_index(
            document_id    = body.document_id,
            corrected_json = body.ocr_json,
        )
    except Exception as exc:
        logger.exception("confirm_and_index failed")
        raise HTTPException(status_code=500, detail=f"Indexing failed: {exc}")

    return result  # { document_id, chunks_indexed }


# ===========================================================================
# Query endpoint
# ===========================================================================

class QueryRequest(BaseModel):
    query: str
    top_n: int = 5


@app.post("/api/query")
async def query(body: QueryRequest) -> dict[str, Any]:
    """
    Embed query → hybrid search → rerank → return top-N results.

    Each result: { rank, chunk_id, document_id, page, bbox, text }
    No scores are returned — the frontend shows only document + highlight.
    """
    if not body.query.strip():
        raise HTTPException(status_code=422, detail="Query cannot be empty.")

    top_n = max(1, min(body.top_n, 20))  # clamp between 1 and 20

    logger.info("Query: %r  top_n=%d", body.query[:80], top_n)

    try:
        results = run_query(query=body.query, top_n=top_n)
    except Exception as exc:
        logger.exception("run_query failed")
        raise HTTPException(status_code=500, detail=f"Query failed: {exc}")

    return {"results": results}


# ===========================================================================
# Document fetch endpoint
# ===========================================================================

# Map file extension → MIME type
_MIME: dict[str, str] = {
    ".pdf":  "application/pdf",
    ".jpg":  "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png":  "image/png",
    ".tif":  "image/tiff",
    ".tiff": "image/tiff",
}


@app.get("/api/document/{document_id}")
async def get_document(document_id: str):
    """
    Fetch original file bytes from Ceph and stream them to the browser.

    Used by the query page to render the document with a highlight overlay.
    """
    logger.info("Document fetch request: %s", document_id)

    try:
        stream, object_name = fetch_document(document_id)
    except Exception as exc:
        logger.exception("fetch_document failed for %s", document_id)
        raise HTTPException(status_code=500, detail=f"Could not fetch document: {exc}")

    if stream is None:
        raise HTTPException(
            status_code=404,
            detail=f"Document '{document_id}' not found in Ceph bucket.",
        )

    suffix      = Path(object_name).suffix.lower()
    media_type  = _MIME.get(suffix, "application/octet-stream")
    file_bytes  = stream.read()

    return StreamingResponse(
        iter([file_bytes]),
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="{object_name}"',
            "Content-Length": str(len(file_bytes)),
        },
    )