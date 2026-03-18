# OCR Service — PaddleOCR‑VL

## 📌 Overview

The **OCR Service** is responsible for extracting structured textual and layout information from administrative documents using **PaddleOCR‑VL**.

This service processes images and PDF documents and produces:

* Recognized text
* Layout structure (titles, paragraphs, tables, etc.)
* Bounding boxes
* Structured outputs (JSON & Markdown)
* Visualization images with detected layout

Unlike experimental setups, this service relies **exclusively on PaddleOCR‑VL** to provide document understanding and structured reconstruction.

---

## 🧩 Supported Inputs

* Images: `.jpg`, `.jpeg`, `.png`, `.tif`, `.tiff`
* Documents: `.pdf`

---

## ⚙️ Installation

### 1️⃣ Install project dependencies

```bash
poetry install
```

### 2️⃣ Install PaddlePaddle GPU (Required)

PaddleOCR‑VL requires the **PaddlePaddle GPU runtime**.

⚠️ The following command is **for NVIDIA GPUs (CUDA 12.6)**.

Install it **inside the Poetry environment**:

```bash
poetry run python -m pip install paddlepaddle-gpu==3.2.1 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/
```

Verify installation:

```bash
poetry run python -c "import paddle; print(paddle.device.get_device())"
```

For more details about PaddleOCR‑VL usage and configuration, see **[the documentation](https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/PaddleOCR-VL.html)**.

---

## 🧠 OCR Pipeline Description

The main execution logic is implemented in `main.py`.

### 1. Model Initialization

```python
PaddleOCRVL(
    use_doc_orientation_classify=True,
    use_doc_unwarping=True,
    use_layout_detection=True,
    format_block_content=True,
)
```

#### Engine Options

* **use_doc_orientation_classify**
  Automatically detects and corrects document rotation (e.g., upside‑down or rotated scans).

* **use_doc_unwarping**
  Corrects perspective distortions commonly found in photographed or curved documents.

* **use_layout_detection**
  Detects document structure such as titles, paragraphs, tables, and other layout elements.

* **format_block_content**
  Cleans and normalizes extracted text blocks for better readability and downstream processing.

These options significantly improve structured document understanding before text reconstruction.

---

### 2. Prediction Phase

```python
pipeline.predict(input_path, return_cls=True)
```

This step generates **raw page‑level OCR predictions**, including layout blocks and recognized text.

---

### 3. Page Restructuring (`restructure_pages`)

```python
pipeline.restructure_pages(
    pages_res,
    merge_tables=merge_tables,
    relevel_titles=True,
    concatenate_pages=True
)
```

This is the most important post‑inference step.

#### What it does:

* **merge_tables**
  Optionally merges tables that span across multiple pages.

* **relevel_titles=True**
  Reconstructs hierarchical document titles (H1, H2, H3…) for better semantic structure.

* **concatenate_pages=True**
  Combines all document pages into a single structured representation instead of isolated page outputs.

The result is a clean, logically ordered document ready for chunking and downstream processing.

---

### 4. Output Generation

For each processed document:

```python
res.save_to_json()
res.save_to_markdown()
res.save_to_img()
```

Generated outputs:

```
ocr_output/
└── document_name/
    ├── result.json
    ├── result.md
    └── visualization.png
```

---

## 🚀 CLI Usage

### Process a single document

```bash
poetry run python main.py --input path/to/file.pdf
```

### CLI Options

| Option           | Description                              |
| ---------------- | ---------------------------------------- |
| `--input`        | Input file (required)                    |
| `--output`       | Output directory (default: `ocr_output`) |
| `--layout`       | Enable visualization images              |
| `--merge-layout` | Merge layout blocks                      |

Example:

```bash
poetry run python main.py \
  --input ./document.pdf \
  --output ./results \
  --layout \
  --merge-layout
```

---

## 🏗️ Role in Global Pipeline

```
Document → Storage Service → OCR Service → Chunk Service → Embedding Service
```

The OCR Service produces structured content that is consumed by the chunking stage.

---

## 📖 Related Documentation

Refer to the main repository README for overall architecture and environment setup.
