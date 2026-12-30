# Intelligent Document Archiving Platform

> Turn scanned Arabic and French documents into an archive you can search by meaning.

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)
![Angular](https://img.shields.io/badge/Angular_18-DD0031?logo=angular&logoColor=white)
![OpenSearch](https://img.shields.io/badge/OpenSearch-005EB8?logo=opensearch&logoColor=white)
![Ceph](https://img.shields.io/badge/Ceph-EF5C55?logo=ceph&logoColor=white)

## 📌 Purpose

This repository is a complete **Intelligent Document Archiving Platform** designed to extract, index, and search large-scale administrative documents with modern AI techniques.

It is a deployable, multi-service system that combines:

- OCR extraction for scanned images and PDFs
- Layout-aware document reconstruction
- Chunking and token-aware text segmentation
- Vector embeddings for semantic search
- Re-ranking for high-quality retrieval
- Storage, orchestration, frontend, and backend integration

---

## 🧠 Project Summary

The platform is built around a **document processing pipeline**. Each stage lives in its own service, so it can evolve independently:

| Service | What it does | Built with |
|---|---|---|
| **Storage** | Keeps original files and chunk data | Ceph (S3-compatible) |
| **OCR** | Extracts text and layout as JSON and Markdown | PaddleOCR-VL |
| **Chunk** | Splits text into chunks of up to 500 tokens with 20% overlap | Qwen3 tokenizer |
| **Embedding** | Embeds chunks and questions, searches and reranks | Qwen3, OpenSearch |
| **Pipeline** | Runs the full workflow behind one API | FastAPI |
| **App** | Scan, review and search screens | Angular, Spring Boot |
| **Demo** | One-page version with a 3D view of the embeddings | FastAPI, UMAP |

---
## 🧩 Architecture Pipeline

```mermaid
flowchart LR
    subgraph Ingestion
        A[Scan or upload] --> B[OCR<br/>PaddleOCR-VL]
        B --> C{Human review}
        C --> E[Chunking]
        E --> F[Embedding<br/>Qwen3]
    end
    subgraph Search
        Q[Question] --> G[Query embedding<br/>Qwen3]
        G --> H[Hybrid search<br/>BM25 + vectors]
        H --> R[Reranking<br/>Qwen3]
        R --> Z[Top results<br/>with source page]
    end
    A -.->|original file| K[(Ceph)]
    E -.->|chunks| K
    F -.->|vectors + text| O[(OpenSearch)]
    O -.-> H
    K -.-> Z
```

**Adding a document**

1. The original file is saved in Ceph.
2. PaddleOCR-VL extracts the text and the page layout.
3. A person reviews the text next to the original page and confirms it.
4. The document is split into chunks that keep their page number and position.
5. Each chunk is embedded and indexed in OpenSearch.

**Searching**

1. The question is embedded with Qwen3.
2. OpenSearch combines keyword search (30%) and vector search (70%) to find 50 candidates.
3. A Qwen3 reranker reads them and keeps the best 5.
4. Each result opens the original page with the relevant area highlighted.

---

## 📁 Repository Structure

```
.
├── app/
│   ├── backend-springboot/    # REST API between the UI and the pipeline
│   ├── frontend-angular/      # Scan, review and search screens
│   └── pipeline_service/      # Orchestrates every stage
├── chunk_service/             # Text to chunks
├── demo/                      # One-page demo
├── embendding_service/        # Embedding, hybrid search, reranking
├── ocr_service/               # Scans to structured text
├── storage_service/           # Ceph / S3 access
└── README.md
```

Each folder represents an independent **service** responsible for a specific pipeline stage.

Most services contain:

- Its own dependencies
- Its own configuration
- A dedicated `README.md` explaining usage and execution

---

## ⚙️ Environment Setup

### What you need

- Python 3.11 and [Poetry](https://python-poetry.org/) (3.10 also works for the OCR service)
- A running **OpenSearch 2.x** instance (2.10 or later) on `localhost:9200`
- A running **Ceph** gateway, or another S3-compatible storage
- An NVIDIA GPU is recommended. The models download on first use.

### 1️⃣ Install pipx (Recommended)

```bash
python -m pip install --user pipx
python -m pipx ensurepath
```

Restart your terminal after installation.

### 2️⃣ Install Poetry using pipx

```bash
pipx install poetry
```

Verify installation:

```bash
poetry --version
```

### 3️⃣ Install the project

```bash
git clone https://github.com/SkanderJaouadi/Intelligent-Archiving-Platform.git
cd Intelligent-Archiving-Platform
poetry config virtualenvs.in-project true

cd ocr_service
poetry install
cd ../demo
poetry install
cd ..

cp storage_service/.env.example storage_service/config/.env
```

Fill in `storage_service/config/.env` with your storage endpoint and keys.

---

### Run the demo

The demo runs the whole pipeline from one page: upload, review, index and search.

```bash
cd demo
poetry run uvicorn main:app --port 8500
```

Open <http://localhost:8500>.

### Run the full application

Use one terminal for each part, starting from the repository root.

```bash
# Pipeline service (port 8082), using the demo environment
cd demo
poetry run python ../app/pipeline_service/main.py
```

```bash
# Backend (port 8081), needs Java 21 and Maven
cd app/backend-springboot
mvn spring-boot:run
```

```bash
# Frontend (port 4200)
cd app/frontend-angular
npm install
npm start
```

The scan page talks to a local scanner agent on `127.0.0.1:7777`, which is not part of this repository. Without a scanner, use the demo.

---

## 🚀 Working with Services

Every stage can also run alone from the command line. Install the service first with `poetry install`.

```bash
# OCR a scanned file
cd ocr_service
poetry run python main.py --input scan.pdf --layout --format
```

```bash
# Split the OCR result into chunks
cd chunk_service
poetry run python main.py --input path/to/result.json --output ./chunks
```

```bash
# Index the chunks
cd embendding_service
poetry run python main.py index --file path/to/chunks.json
```

---

## 📖 Additional Documentation

Each service has its own README with its options and examples:
[OCR](ocr_service/README.md) · [Chunking](chunk_service/README.md) · [Embedding and search](embendding_service/README.md) · [Storage](storage_service/README.md) · [Pipeline API](app/pipeline_service/README.md) · [Demo](demo/README.md)

---

## 👤 Author

**Skander Jaouadi**, Computer Systems Engineering graduate (ISSAT Sousse), focused on AI and machine learning. [GitHub](https://github.com/SkanderJaouadi)
