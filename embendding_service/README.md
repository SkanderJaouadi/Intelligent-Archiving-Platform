# Embedding & Reranking Service — Qwen3 Pipeline

## 📌 Overview

This service is responsible for transforming document chunks into vector embeddings and improving retrieval quality using a **two-stage pipeline**:

* **Embedding (Indexing & Retrieval)** using Qwen3 Embedding
* **Reranking (Refinement during Query only)** using Qwen3-Reranker

It is designed to work both:

* as a **standalone CLI tool**
* and as part of a **larger document understanding system**

---

## 🧠 Pipeline Architecture

### 🔹 Indexing Phase 

```
Chunks (JSON)
      ↓
Embedding 
      ↓
Stored Embeddings (OpenSearch)
```

---

### 🔹 Query Phase (Online)

```
User Query
      ↓
Query Embedding 
      ↓
Vector Search (Top-K candidates)
      ↓
Reranker 
      ↓
Final Ranked Results
```

---

### 🌍 Global Project Pipeline

```
Document
   ↓
OCR Service
   ↓
Chunk Service
   ↓
Embedding Service (Indexing Phase)
   ↓
(OpenSearch — Placeholder)

Query Phase:
   → Query Embedding
   → Retrieval
   → Reranking
   ↓
Final Retrieval System
```

---

## ⚙️ Installation

### 1️⃣ Install dependencies

```bash
poetry install
```

---

## 🧩 Components Description

### 1. Embedder (`embedder.py`)

Responsible for generating vector representations.

#### Key Features:

* Uses **Qwen3 Embedding model**
* Supports:

  * Document chunk embedding (**index phase**)
  * Query embedding (**query phase**)

#### Asymmetric Setup:

* **Chunks → no instruct**
* **Query → with instruct**

#### Functions:

* `index_chunks(file)`
* `embed_query(text)`

---

### 2. Reranker (`reranker.py`)

Used **only during the query phase** to improve ranking.

#### Key Idea:

Instead of similarity, it computes:

```
Score = P(yes) / (P(yes) + P(no))
```

Meaning:
**"Does this document answer the query?"**

---

#### Prompt Format:

```
<instruct>
Query: ...
Document: ...
Relevant:
```

---

#### Output:

* Reorders retrieved candidates
* Keeps `chunk_id` as pointer to original data

---

### 3. CLI Interface (`main.py`)

Provides 3 main commands:

| Command  | Description                          |
| -------- | ------------------------------------ |
| `index`  | Embed chunks (index phase)           |
| `query`  | Embed a query                        |
| `rerank` | Rerank candidates (query phase only) |

---

## 🚀 Usage

### 1️⃣ Index (Embed chunks)

```bash
poetry run python main.py index --file chunks.json
```

Optional preview:

```bash
poetry run python main.py index --file chunks.json --preview
```

---

### 2️⃣ Query (Embed a query)

```bash
poetry run python main.py query --text "What is this document about?"
```

---

### 3️⃣ Rerank (Query Phase Only)

```bash
poetry run python main.py rerank \
  --query "invoice total amount" \
  --candidates candidates.json \
  --top-n 10
```

---

## 📂 Outputs


### 🔹 1. Embedded Chunks Output

File:

```
chunks_embedded.json
```

Structure:

```json
[
  {
    "_id": "chunk_1",
    "text": "This is a chunk...",
    "embedding": [0.12, -0.45, ...]
  }
]
```

---

### 🔹 2. Query Embedding Output

File:

```
query_embedding.json
```

Structure:

```json
{
  "query": "example query",
  "embedding": [0.11, -0.22, ...]
}
```

---

### 🔹 3. Reranker Output

File:

```
rerank_results.json
```

Structure:

```json
[
  {
    "rank": 1,
    "chunk_id": "chunk_5",
    "rerank_score": 0.92,
    "first_stage_score": 0.81,
    "text": "Relevant chunk text..."
  }
]
```

---

## 🧠 Important Design Notes

### ✔️ Asymmetric Embedding

* Documents → neutral embeddings
* Queries → guided by instruct

---

### ✔️ Reranker Behavior

* Completely **reorders results**
* Scores are **NOT comparable** to embedding similarity
* Focuses on **semantic relevance**

---

### ✔️ Chunk Pointer Design

Only `chunk_id` is stored in results.

➡️ All metadata is retrieved later from original chunk files.

---

## 🔎 OpenSearch Integration

### Setup: Initialize Hybrid Pipeline

Before running queries through the system, you must **create the `hybrid-pipeline` in OpenSearch**.

This pipeline combines BM25 (full-text search) and kNN (vector search) results using arithmetic mean scoring.

#### 1️⃣ Run Setup Script (First Time Only)

```bash
poetry run python setup_pipeline.py
```

This script will:
- Check if OpenSearch is running at the URL in `config/.env`
- Create the `hybrid-pipeline` with arithmetic mean combination
- Report success or any errors

**Output:**
```
OpenSearch Hybrid Pipeline Setup
==============================================================================
OpenSearch URL: http://localhost:9200

✓ OpenSearch is reachable
Pipeline 'hybrid-pipeline' not found

Creating pipeline at: http://localhost:9200/_search/pipeline/hybrid-pipeline
Pipeline body: {...}
Status: 201
✓ Pipeline created successfully!

Setup complete!
```

#### 2️⃣ Configuration

The pipeline name is defined in `config/config.py`:

```python
PIPELINE_NAME = "hybrid-pipeline"
```

If you change the pipeline name, update both:
1. `config/config.py`
2. Rerun `setup_pipeline.py`

#### 3️⃣ Troubleshooting

**Error: "Cannot reach OpenSearch"**
- Ensure OpenSearch is running: `docker-compose up` (or your startup method)
- Check `config/.env` has correct `OPENSEARCH_HOST` and `OPENSEARCH_PORT`

**Error: "Pipeline hybrid-pipeline is not defined" (HTTP 400)**
- Run `poetry run python setup_pipeline.py` again
- Check OpenSearch Dashboard → Search Pipeline Management

**Pipeline already exists (HTTP 409)**
- This is OK — the pipeline is already configured
- You can change OpenSearch configuration in OpenSearch Dashboard if needed

---

## 📖 Related Documentation

Refer to the main repository README for overall architecture and environment setup.
