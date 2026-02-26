# Intelligent Document Archiving & Advanced Search Platform

## 📌 Project Overview

This repository contains the implementation of my **Final Year Project (PFE)** titled:

**"Design and Deployment of an Intelligent Archiving Platform with Advanced Search for Large‑Scale Administrative Documents"**.

The goal of this project is to build a scalable platform capable of:

- Extracting information from documents (images & PDFs)
- Comparing and evaluating multiple OCR engines to achieve optimal recognition quality
- Structuring and chunking extracted content
- Generating embeddings for semantic search
- Storing documents and metadata efficiently
- Enabling intelligent document retrieval using modern AI techniques

The system follows a **microservices-oriented architecture**, where each main processing phase is isolated into its own service.

---

## 🏗️ Repository Structure

```
.
├── app/
├── ocr_service/
├── chunk_service/
├── embedding_service/
├── storage_service/
└── README.md
```

Each folder represents an independent **service** responsible for a specific pipeline stage.

Every service contains:

- Its own dependencies
- Its own configuration
- A dedicated `README.md` explaining usage and execution

---

## ⚙️ Environment Setup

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

---

## 🚀 Working with Services

Each service is independent and must be installed separately.

Example:

```bash
cd ocr_service
poetry install
```

Run commands described inside the service README file.

Repeat the same steps for:

- `ocr_service`
- `chunk_service`
- `embedding_service`
- `storage_service`

---

## 🧩 Architecture Pipeline

1. **OCR Service** → Extracts text & layout information from documents
2. **Chunk Service** → Splits structured content into semantic chunks
3. **Embedding Service** → Converts chunks into vector embeddings
4. **Storage Service** → Stores documents, metadata, and vectors
5. **Application Layer** → Provides orchestration and search interface

---

## 📖 Additional Documentation

Detailed instructions, configuration steps, and execution examples are available inside each service directory:

```
<service_name>/README.md
```

---

##
