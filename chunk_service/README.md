# Chunk Service — PaddleOCR JSON to Document Chunks

## 📌 Overview

The **Chunk Service** processes the JSON outputs from **OCR Service (PaddleOCR‑VL)** and converts the detected text and layout into **tokenized chunks** ready for embeddings.

This service is responsible for:

* Normalizing OCR text
* Splitting content into logical chunks per page
* Handling overlaps between chunks
* Saving structured JSON output for downstream processing (embedding service, search)

It ensures that long documents are broken into manageable pieces while preserving semantic context.

---

## ⚙️ Installation

Install project dependencies using Poetry:

```bash
poetry install
```

Ensure that the OCR outputs (JSON files) exist in the specified directory before running this service.

---

## 🧠 Tokenization and Chunking

This service uses **HuggingFace tokenizers** to count tokens and split text. Supported tokenizers:

* `e5` → `intfloat/e5-base`
* `m3` → `BAAI/bge-m3`
* `qwen3` → `Qwen/Qwen3-Embedding-0.6B`

### Recommendation

* Use the tokenizer that matches your embedding model to ensure accurate token count.
* The default is `e5`, but if you plan to use `m3` or `qwen3` embeddings later, change the tokenizer accordingly.

Chunk splitting uses `max_tokens` and `overlap_ratio` parameters to manage chunk length and preserve context between chunks.

---

## 🗂️ Output

The service generates a single JSON file per document containing all chunks with metadata:

* **chunk_id** — Unique ID for each chunk
* **document_id** — Original document name or ID
* **page** — Page number of the chunk
* **chunk_index** — Sequential index of the chunk
* **text** — Chunk text content
* **token_count** — Number of tokens in the chunk
* **bbox** — Bounding box covering all merged blocks in the chunk
* **block_ids** — IDs of original OCR blocks included in the chunk
* **contains_image_ocr** — Flag indicating if an image block exists

Example output directory:

```
chunks/
└── document_name_chunks.json
```

---

## 🚀 CLI Usage

### Process a single OCR JSON file

```bash
poetry run python main.py --input path/to/document.json
```

### CLI Options

| Option         | Description                                           |
| -------------- | ----------------------------------------------------- |
| `--input`      | Path to PaddleOCR JSON file (required)                |
| `--output`     | Directory to store chunked JSON (default: `./chunks`) |
| `--max-tokens` | Maximum tokens per chunk (default: 500)               |
| `--min-tokens` | Minimum tokens per chunk (default: 150)               |
| `--overlap`    | Overlap ratio between chunks (0-1, default: 0.2)      |
| `--tokenizer`  | Tokenizer to use (`e5`, `m3`, `qwen3`, default: `e5`) |
| `--dry-run`    | Only print chunk statistics, do not save output       |

### Example

```bash
poetry run python main.py \
  --input ./ocr_output/document.json \
  --output ./chunks \
  --max-tokens 500 \
  --overlap 0.2 \
  --tokenizer e5
```

This will generate a JSON file containing all chunks with metadata as described above.

---

## 🏗️ Role in Global Pipeline

```
Document → Storage Service → OCR Service → Chunk Service → Embedding Service 
```

The Chunk Service prepares the document for embedding and semantic search.

---

## 📖 Related Documentation

Refer to the **OCR Service README** for input preparation and **embedding service** for downstream usage.
