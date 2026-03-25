"""
pipeline_index.py — Indexation Pipeline
-----------------------------------------
Orchestrates the full document indexation flow:
  1. Upload file to Ceph bucket 'docs' via storage_service
  2. Run OCR via ocr_service (called as subprocess — Python 3.10 isolated env)
  3. Return OCR JSON to caller for human-in-the-loop correction
  4. Accept corrected OCR JSON, run chunk_service
  5. Embed chunks and index into OpenSearch via embendding_service

Python version note
-------------------
- ocr_service requires Python 3.10.11 and runs in its own Poetry env.
  It is invoked via subprocess so there is zero import-level conflict.
- chunk_service (3.11.4) and embendding_service (3.11.9) are imported
  directly since the app runs on Python 3.11+.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Resolve sibling service directories
# ---------------------------------------------------------------------------

_APP_DIR      = Path(__file__).parent.resolve()
_PROJECT_ROOT = _APP_DIR.parent.resolve()

_STORAGE_DIR = _PROJECT_ROOT / "storage_service"
_CHUNK_DIR   = _PROJECT_ROOT / "chunk_service"
_EMBED_DIR   = _PROJECT_ROOT / "embendding_service"
_OCR_DIR     = _PROJECT_ROOT / "ocr_service"

# Add each service root to sys.path so their top-level modules are importable.
# Each service file resolves its own sub-paths (config/, etc.) via __file__,
# so no further path manipulation is needed here.
for _p in [str(_STORAGE_DIR), str(_CHUNK_DIR), str(_EMBED_DIR)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

# ---------------------------------------------------------------------------
# Direct imports (Python 3.11+ services)
# ---------------------------------------------------------------------------

from bucket import create_bucket        # storage_service
from object import upload_file          # storage_service
from chunk_builder import build_chunks  # chunk_service
from embedder import index_chunks       # embendding_service

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BUCKET_NAME    = "docs"
OCR_OUTPUT_DIR = _APP_DIR / "ocr_tmp"
CHUNK_DIR_OUT  = _APP_DIR / "chunk_tmp"

OCR_OUTPUT_DIR.mkdir(exist_ok=True)
CHUNK_DIR_OUT.mkdir(exist_ok=True)


# ===========================================================================
# Step 1 + 2 — Upload to Ceph  →  OCR  →  return JSON for review
# ===========================================================================

def upload_and_ocr(
    file_bytes: bytes,
    filename:   str,
) -> dict[str, Any]:
    """
    Save *file_bytes* to Ceph under bucket 'docs', then run OCR via
    subprocess (ocr_service's own Poetry 3.10 venv).

    Returns
    -------
    {
        "document_id": str,   — stem of filename, unique-ified
        "object_name": str,   — key stored in Ceph
        "ocr_json":    dict,  — full PaddleOCR-VL JSON output
    }

    Raises
    ------
    RuntimeError  if OCR subprocess fails.
    """
    # ── 1. Ensure the bucket exists ──────────────────────────────────────
    try:
        create_bucket(BUCKET_NAME)
    except Exception:
        pass  # bucket may already exist — ignore

    # ── 2. Build a collision-free document_id and object key ─────────────
    stem        = Path(filename).stem
    suffix      = Path(filename).suffix.lower()
    document_id = f"{stem}_{uuid.uuid4().hex[:8]}"
    object_name = f"{document_id}{suffix}"

    # ── 3. Upload to Ceph ─────────────────────────────────────────────────
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        result_msg = upload_file(BUCKET_NAME, tmp_path, object_name)
        logger.info("Ceph upload: %s", result_msg)
    finally:
        os.unlink(tmp_path)

    # ── 4. Run OCR in isolated subprocess ─────────────────────────────────
    ocr_out_dir = OCR_OUTPUT_DIR / document_id
    ocr_out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(file_bytes)
        ocr_input_path = tmp.name

    try:
        ocr_json = _run_ocr_subprocess(ocr_input_path, str(ocr_out_dir))
    finally:
        os.unlink(ocr_input_path)

    return {
        "document_id": document_id,
        "object_name": object_name,
        "ocr_json":    ocr_json,
    }


def _run_ocr_subprocess(input_path: str, output_dir: str) -> dict:
    """
    Call ocr_service via its dedicated Python venv.
    The OCR subprocess uses its own Poetry venv (Python 3.10.11).
    
    Uses the absolute path to the venv's python.exe instead of `poetry run`
    for better reliability in subprocess calls.
    """
    # Use the explicit venv Python instead of `poetry run` to ensure
    # the subprocess picks up the correct environment
    ocr_python = _OCR_DIR / ".venv" / "Scripts" / "python.exe"
    if not ocr_python.exists():
        # Fallback for Unix-like systems
        ocr_python = _OCR_DIR / ".venv" / "bin" / "python"
    
    if not ocr_python.exists():
        raise RuntimeError(
            f"OCR service Python executable not found at {ocr_python}. "
            f"Please run 'cd {_OCR_DIR} && poetry install' to set up the OCR service."
        )
    
    cmd = [
        str(ocr_python),
        "main.py",
        "--input", input_path,
        "--output", output_dir,
    ]

    logger.info("Running OCR subprocess: %s", " ".join(cmd))
    t0 = time.perf_counter()

    # Set UTF-8 encoding for subprocess to avoid Windows encoding issues
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.run(
        cmd,
        cwd=str(_OCR_DIR),
        capture_output=True,
        text=True,
        timeout=600,
        env=env,
    )

    elapsed = time.perf_counter() - t0
    logger.info("OCR subprocess finished in %.1fs  returncode=%d", elapsed, proc.returncode)

    if proc.returncode != 0:
        logger.error("OCR stderr:\n%s", proc.stderr)
        raise RuntimeError(
            f"OCR subprocess failed (exit {proc.returncode}):\n{proc.stderr[-800:]}"
        )

    # Locate the JSON output written by ocr.py
    stem      = Path(input_path).stem
    json_path = Path(output_dir) / stem / "result.json"

    if not json_path.exists():
        candidates = list(Path(output_dir).rglob("*.json"))
        if not candidates:
            raise RuntimeError(
                f"OCR finished but no JSON output found under {output_dir}"
            )
        json_path = candidates[0]
        logger.warning("Used fallback JSON path: %s", json_path)

    with json_path.open("r", encoding="utf-8") as f:
        return json.load(f)


# ===========================================================================
# Step 4 + 5 — Receive corrected JSON  →  Chunk  →  Embed + Index
# ===========================================================================

def confirm_and_index(
    document_id:    str,
    corrected_json: dict,
) -> dict[str, Any]:
    """
    Accept the human-corrected OCR JSON, chunk it, embed the chunks,
    and index them into OpenSearch.

    Returns
    -------
    {
        "document_id":    str,
        "chunks_indexed": int,
    }
    """
    # ── Chunk ─────────────────────────────────────────────────────────────
    logger.info("Chunking document: %s", document_id)
    chunk_result = build_chunks(
        ocr_json      = corrected_json,
        document_id   = document_id,
        max_tokens    = 500,
        min_tokens    = 150,
        overlap_ratio = 0.2,
        dry_run       = False,
        output_dir    = str(CHUNK_DIR_OUT),
    )

    chunk_file = CHUNK_DIR_OUT / f"{document_id}_chunks.json"
    logger.info("Chunks written: %d  →  %s", chunk_result["chunk_count"], chunk_file)

    # ── Embed + index ─────────────────────────────────────────────────────
    logger.info("Embedding and indexing: %s", document_id)
    indexed_docs   = index_chunks(str(chunk_file), upload=True)
    chunks_indexed = len(indexed_docs)
    logger.info("Indexed %d chunks into OpenSearch", chunks_indexed)

    return {
        "document_id":    document_id,
        "chunks_indexed": chunks_indexed,
    }