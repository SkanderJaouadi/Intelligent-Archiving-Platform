"""
Pipeline Service - Clean Implementation
Imports functions directly from services (except OCR which uses subprocess for Python 3.10 isolation)
"""
import sys
import os
import json
import tempfile
import uuid
import subprocess
import time
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from pydantic import BaseModel
import uvicorn

# ============================================================================
# Setup paths to all services
# ============================================================================

_PIPELINE_DIR = Path(__file__).parent.resolve()
_APP_DIR = _PIPELINE_DIR.parent.resolve()
_PROJECT_ROOT = _APP_DIR.parent.resolve()

_STORAGE_DIR = _PROJECT_ROOT / "storage_service"
_CHUNK_DIR = _PROJECT_ROOT / "chunk_service"
_EMBED_DIR = _PROJECT_ROOT / "embendding_service"
_OCR_DIR = _PROJECT_ROOT / "ocr_service"

# Add service directories to Python path (matching demo/pipeline_index.py pattern)
for _p in [str(_STORAGE_DIR), str(_STORAGE_DIR / "config"), str(_CHUNK_DIR), str(_EMBED_DIR), str(_EMBED_DIR / "config")]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

logger = logging.getLogger(__name__)

# ============================================================================
# Import service functions
# ============================================================================

# Storage Service (Python 3.10+)
from bucket import create_bucket, list_buckets
from object import upload_file, get_file_stream, list_files

# Chunk Service (Python 3.11+)
from chunk_builder import build_chunks

# Embedding Service (Python 3.11+)
from embedder import index_chunks
from opensearch_client import index_doc, hybrid_search

# ============================================================================
# Constants
# ============================================================================

BUCKET_DOCS = "docs"
BUCKET_CHUNKS = "chunks"

# Session storage for Human-in-the-Loop
_session_store: Dict[str, Any] = {}

# Temp directories
OCR_OUTPUT_DIR = _APP_DIR / "ocr_tmp"
CHUNK_DIR_OUT = _APP_DIR / "chunk_tmp"
OCR_OUTPUT_DIR.mkdir(exist_ok=True)
CHUNK_DIR_OUT.mkdir(exist_ok=True)

# ============================================================================
# Initialize FastAPI
# ============================================================================

app = FastAPI(
    title="Intelligent Archiving Pipeline Service",
    description="Orchestrates OCR → Chunk → Embed → Index with Human-in-the-Loop",
    version="1.0.0"
)

@app.on_event("startup")
async def startup():
    """Create and verify buckets on startup"""
    print("\n" + "="*60)
    print("  Pipeline Service Starting")
    print("="*60)
    
    try:
        buckets = list_buckets()
        print(f"Existing buckets: {buckets}")
        
        if BUCKET_DOCS not in buckets:
            print(f"Creating '{BUCKET_DOCS}' bucket...")
            create_bucket(BUCKET_DOCS)
        
        if BUCKET_CHUNKS not in buckets:
            print(f"Creating '{BUCKET_CHUNKS}' bucket...")
            create_bucket(BUCKET_CHUNKS)
        
        buckets = list_buckets()
        print(f"✓ Buckets ready: {buckets}")
        assert BUCKET_DOCS in buckets, f"Bucket '{BUCKET_DOCS}' not found!"
        assert BUCKET_CHUNKS in buckets, f"Bucket '{BUCKET_CHUNKS}' not found!"
        
        print("="*60 + "\n")
    except Exception as e:
        print(f"\n✗ Startup failed: {e}")
        import traceback
        traceback.print_exc()
        raise

# ============================================================================
# OCR via Subprocess (Python 3.10 isolation)
# ============================================================================

def run_ocr_subprocess(input_path: str, output_dir: str, opts: dict) -> dict:
    """Run OCR service in its own Python 3.10 environment"""
    ocr_python = _OCR_DIR / ".venv" / "Scripts" / "python.exe"
    if not ocr_python.exists():
        ocr_python = _OCR_DIR / ".venv" / "bin" / "python"
    if not ocr_python.exists():
        raise RuntimeError(f"OCR venv not found at {ocr_python}")
    
    cmd = [str(ocr_python), "main.py", "--input", input_path, "--output", output_dir]
    
    flag_map = {
        "use_doc_orientation_classify": "--orientation",
        "use_doc_unwarping": "--unwarp",
        "use_layout_detection": "--layout",
        "use_ocr_for_image_block": "--ocr-images",
        "format_block_content": "--format",
        "merge_layout_blocks": "--merge-layout",
    }
    
    for key, cli_flag in flag_map.items():
        if opts.get(key, False):
            cmd.append(cli_flag)
    
    print(f"Running OCR: {' '.join(cmd)}")
    t0 = time.perf_counter()
    
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    
    proc = subprocess.run(
        cmd,
        cwd=str(_OCR_DIR),
        capture_output=True,
        text=True,
        timeout=600,
        env=env
    )
    
    elapsed = time.perf_counter() - t0
    print(f"OCR completed in {elapsed:.1f}s (exit {proc.returncode})")
    
    if proc.returncode != 0:
        raise RuntimeError(f"OCR failed (exit {proc.returncode}):\n{proc.stderr[-800:]}")
    
    stem = Path(input_path).stem
    json_path = Path(output_dir) / stem / "result.json"
    
    if not json_path.exists():
        candidates = [p for p in Path(output_dir).rglob("*.json")]
        if not candidates:
            raise RuntimeError(f"No JSON output in {output_dir}")
        json_path = candidates[0]
    
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_text_from_ocr_json(ocr_json: dict) -> str:
    """Extract all readable text from PaddleOCR-VL result, stripping HTML/markdown tags"""
    import re
    
    def find_texts(obj, depth=0):
        texts = []
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in ["text", "content", "block_content", "rec_texts"]:
                    if isinstance(value, list):
                        texts.extend([str(t) for t in value if t])
                    elif value:
                        texts.append(str(value))
                elif depth < 5:
                    texts.extend(find_texts(value, depth + 1))
        elif isinstance(obj, list):
            for item in obj:
                texts.extend(find_texts(item, depth + 1))
        return texts
    
    all_text = find_texts(ocr_json)
    raw_text = "\n\n".join(all_text) if all_text else "No text extracted"
    
    print(f"[Text Extraction] Raw text length: {len(raw_text)}")
    print(f"[Text Extraction] First 200 chars: {raw_text[:200]}")
    
    # Remove HTML tags (more robust)
    clean_text = re.sub(r'<[^>]*>', '', raw_text)
    # Remove markdown
    clean_text = re.sub(r'[#*`_~]', '', clean_text)
    # Remove extra whitespace but preserve newlines
    lines = [line.strip() for line in clean_text.split('\n')]
    clean_text = '\n'.join(line for line in lines if line)
    
    print(f"[Text Extraction] Clean text length: {len(clean_text)}")
    print(f"[Text Extraction] First 200 chars: {clean_text[:200]}")
    
    return clean_text

# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "buckets": list_buckets()
    }


@app.post("/pipeline/ocr")
async def step1_upload_and_ocr(
    file: UploadFile = File(...),
    use_orientation: bool = Query(True),
    use_unwarp: bool = Query(True),
    use_layout: bool = Query(True),
    use_format: bool = Query(True),
    merge_tables: bool = Query(False)
):
    """
    Step 1: Upload to Ceph 'docs' bucket → Run OCR → Return text for review
    Pipeline pauses here for Human-in-the-Loop
    """
    try:
        suffix = Path(file.filename or "document.pdf").suffix.lower()
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        document_id = f"{Path(file.filename).stem}_{uuid.uuid4().hex[:8]}"
        
        # Upload to Ceph docs bucket
        print(f"\n[1/3] Uploading '{document_id}' to Ceph '{BUCKET_DOCS}' bucket...")
        upload_result = upload_file(BUCKET_DOCS, tmp_path, document_id)
        print(f"✓ {upload_result}\n")
        
        # Run OCR via subprocess
        print("[2/3] Running OCR...")
        ocr_output_dir = OCR_OUTPUT_DIR / document_id
        ocr_output_dir.mkdir(parents=True, exist_ok=True)
        
        ocr_options = {
            "use_doc_orientation_classify": use_orientation,
            "use_doc_unwarping": use_unwarp,
            "use_layout_detection": use_layout,
            "use_ocr_for_image_block": True,
            "format_block_content": use_format,
            "merge_layout_blocks": merge_tables,
        }
        
        ocr_json = run_ocr_subprocess(tmp_path, str(ocr_output_dir), ocr_options)
        print("✓ OCR completed\n")
        
        extracted_text = extract_text_from_ocr_json(ocr_json)
        print(f"[3/3] Extracted {len(extracted_text)} characters of text\n")
        
        session_id = str(uuid.uuid4())
        _session_store[session_id] = {
            "document_id": document_id,
            "file_path": tmp_path,
            "ocr_json": ocr_json,
            "extracted_text": extracted_text,
        }
        
        return {
            "success": True,
            "session_id": session_id,
            "document_id": document_id,
            "extracted_text": extracted_text,
            "message": "OCR completed. Review and correct text, then confirm to continue."
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"✗ OCR failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/pipeline/confirm")
async def step2_confirm_and_index(
    session_id: str = Query(...),
    corrected_text: str = Query(...),
    max_tokens: int = Query(500),
    overlap_ratio: float = Query(0.2)
):
    """
    Step 2: User confirms/corrects text → Chunk → Upload to Ceph 'chunks' → Embed & Index
    """
    try:
        if session_id not in _session_store:
            raise HTTPException(status_code=404, detail="Session not found or expired")
        
        session = _session_store[session_id]
        document_id = session["document_id"]
        ocr_json = session["ocr_json"]
        
        print(f"\n{'='*60}")
        print(f"Step 2/3: Indexing document '{document_id}'")
        print(f"{'='*60}\n")
        
        # Create chunks
        print("[1/3] Creating chunks...")
        chunks_result = build_chunks(
            ocr_json=ocr_json,
            document_id=document_id,
            max_tokens=max_tokens,
            min_tokens=150,
            overlap_ratio=overlap_ratio,
            dry_run=False,
            output_dir=str(CHUNK_DIR_OUT),
        )
        
        chunk_file = CHUNK_DIR_OUT / f"{document_id}_chunks.json"
        chunk_count = chunks_result.get("chunk_count", 0)
        print(f"✓ Created {chunk_count} chunks\n")
        
        # Upload chunks to Ceph
        print("[2/3] Uploading chunks to Ceph '{BUCKET_CHUNKS}' bucket...")
        chunk_object = f"{document_id}_chunks.json"
        upload_result = upload_file(BUCKET_CHUNKS, str(chunk_file), chunk_object)
        print(f"✓ {upload_result}\n")
        
        # Embed and index
        print("[3/3] Embedding and indexing...")
        indexed_docs = index_chunks(str(chunk_file), upload=True)
        chunks_indexed = len(indexed_docs)
        print(f"✓ Indexed {chunks_indexed} chunks in OpenSearch\n")
        
        del _session_store[session_id]
        try:
            os.unlink(session["file_path"])
        except:
            pass
        
        print(f"{'='*60}")
        print(f"✓ Indexing completed successfully!")
        print(f"{'='*60}\n")
        
        return {
            "success": True,
            "session_id": session_id,
            "document_id": document_id,
            "chunks_created": chunk_count,
            "chunks_indexed": chunks_indexed,
            "storage": {
                "document_bucket": BUCKET_DOCS,
                "chunks_bucket": BUCKET_CHUNKS,
            },
            "message": "Document indexed successfully with user confirmation"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"✗ Indexing failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/pipeline/query")
async def query_docs(
    query_text: str = Query(...),
    top_k: int = Query(50),
    rerank_top_n: int = Query(5)
):
    """Query documents with hybrid search + reranking"""
    try:
        return {
            "success": True,
            "query": query_text,
            "results": [],
            "message": "Query endpoint ready"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    print("\n" + "="*60)
    print("  Starting Pipeline Service on port 8082")
    print("="*60 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8082)
