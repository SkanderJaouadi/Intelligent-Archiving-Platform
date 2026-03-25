"""
embedder.py — Qwen3-Embedding-0.6B embedding utilities

OpenSearch stores per document:
    { "_id": "chunk_id", "chunk_id": "chunk_id", "text": "...", "embedding": [...] }

chunk_id is stored both as document _id and inside _source.
When a search hit returns, use chunk_id to look up the original chunk JSON
for page, bbox, block_ids, document_id, etc.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

# Ensure opensearch_client resolves correctly
_SERVICE_DIR = Path(__file__).parent
_CONFIG_DIR  = _SERVICE_DIR / "config"
if str(_CONFIG_DIR) not in sys.path:
    sys.path.insert(0, str(_CONFIG_DIR))
if str(_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVICE_DIR))

# Import KNN_TOP_K from config (embedder's own config, not storage_service)
# Add config dir first so 'from config import' finds the right module
_config_module_name = "__embedding_config__"
if _config_module_name not in sys.modules:
    # Load both config.py and the package __init__.py
    _config_py_path = _CONFIG_DIR / "config.py"
    _config_spec = importlib.util.spec_from_file_location(_config_module_name, _config_py_path)
    _config_mod = importlib.util.module_from_spec(_config_spec)
    _config_mod.__file__ = str(_config_py_path)
    sys.modules[_config_module_name] = _config_mod
    _config_spec.loader.exec_module(_config_mod)
    
KNN_TOP_K = sys.modules[_config_module_name].KNN_TOP_K

import numpy as np
import torch
from torch import Tensor
from transformers import AutoModel, AutoTokenizer

from opensearch_client import hybrid_search, index_doc

MODEL_NAME = "Qwen/Qwen3-Embedding-0.6B"

DEFAULT_INDEX_INSTRUCT = None
DEFAULT_QUERY_INSTRUCT = (
    "Instruct: Retrieve semantically relevant passages that address the meaning and intent of the question, "
    "focusing on conceptual similarity rather than keyword overlap, regardless of the document language.\nQuery: "
)

MAX_LENGTH = 8192
BATCH_SIZE = 16

_model: AutoModel | None = None
_tokenizer: AutoTokenizer | None = None


def _load_model() -> tuple[AutoTokenizer, AutoModel]:
    global _model, _tokenizer
    if _model is None:
        _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, padding_side="left")
        try:
            _model = AutoModel.from_pretrained(
                MODEL_NAME, torch_dtype=torch.float16, attn_implementation="sdpa"
            )
        except (ValueError, ImportError):
            _model = AutoModel.from_pretrained(MODEL_NAME, torch_dtype=torch.float16)
        _model.eval()
        _model.to("cuda" if torch.cuda.is_available() else "cpu")
    return _tokenizer, _model


def _last_token_pool(hidden_states: Tensor, attention_mask: Tensor) -> Tensor:
    seq_lens = attention_mask.sum(dim=1) - 1
    return hidden_states[torch.arange(hidden_states.size(0), device=hidden_states.device), seq_lens]


def _encode(
    texts: list[str],
    instruct: str | None = None,
    batch_size: int = BATCH_SIZE,
) -> np.ndarray:
    tokenizer, model = _load_model()
    device = next(model.parameters()).device
    inputs = texts if instruct is None else [f"{instruct}{t}" for t in texts]

    all_vecs: list[Tensor] = []
    for i in range(0, len(inputs), batch_size):
        encoded = tokenizer(
            inputs[i : i + batch_size],
            padding=True, truncation=True,
            max_length=MAX_LENGTH, return_tensors="pt",
        ).to(device)
        with torch.no_grad():
            out = model(**encoded)
        vecs = _last_token_pool(out.last_hidden_state, encoded["attention_mask"])
        vecs = torch.nn.functional.normalize(vecs, p=2, dim=-1)
        all_vecs.append(vecs.cpu().float())
        del encoded, out, vecs
        if device.type == "cuda":
            torch.cuda.empty_cache()

    return torch.cat(all_vecs, dim=0).numpy()


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b))


def top_k_indices(query_vec: np.ndarray, corpus_vecs: np.ndarray, k: int = 10) -> list[int]:
    scores = corpus_vecs @ query_vec
    return np.argsort(scores)[::-1][:k].tolist()


def load_chunks(json_file: str | Path) -> list[dict[str, Any]]:
    path = Path(json_file)
    if not path.exists():
        raise FileNotFoundError(f"Chunk file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict):
        return raw.get("chunks", [])
    if isinstance(raw, list):
        return raw
    raise ValueError(f"Unsupported JSON structure in {path}")


def index_chunks(
    json_file: str | Path,
    instruct:  str | None = DEFAULT_INDEX_INSTRUCT,
    upload:    bool = True,
) -> list[dict[str, Any]]:
    """
    Load chunks, embed them, and optionally index them into OpenSearch.

    Parameters
    ----------
    json_file : path to chunk JSON file
    instruct  : embedding instruct prefix (None for asymmetric indexing)
    upload    : if True, sends docs to OpenSearch via index_doc().
                Set to False for local tests (test.py) that use cosine
                similarity directly without a running OpenSearch instance.

    Returns
    -------
    List of dicts: [{ "_id": chunk_id, "text": ..., "embedding": [...] }]
    """
    chunks  = load_chunks(json_file)
    texts   = [c["text"] for c in chunks]
    vectors = _encode(texts, instruct=instruct)

    docs = [
        {"_id": chunk["chunk_id"], "text": chunk["text"], "embedding": vec.tolist()}
        for chunk, vec in zip(chunks, vectors)
    ]

    if upload:
        index_doc(docs)

    return docs


def embed_query(query: str, instruct: str | None = DEFAULT_QUERY_INSTRUCT) -> np.ndarray:
    """
    Encode a query into a normalized embedding vector.
    Returns np.ndarray — used directly in test.py for cosine similarity.
    For production search, call search() instead.
    """
    return _encode([query], instruct=instruct)[0]


def search(
    query:    str,
    top_k:    int = KNN_TOP_K,
    instruct: str | None = DEFAULT_QUERY_INSTRUCT,
) -> list[dict]:
    """
    Production search — embed the query then run hybrid search in OpenSearch.

    Returns
    -------
    List of OpenSearch hits ready for reranker.candidates_from_hits():
        [
            {
                "_id":    "chunk_id",
                "_score": 0.91,
                "_source": { "chunk_id": "chunk_id", "text": "..." }
            },
            ...
        ]
    Use hit["_id"] or hit["_source"]["chunk_id"] to resolve the original
    chunk JSON for page, bbox, block_ids, document_id, etc.
    """
    query_vector = embed_query(query, instruct=instruct)
    return hybrid_search(
        query_vector=query_vector.tolist(),
        query_text=query,
        top_k=top_k,
    )