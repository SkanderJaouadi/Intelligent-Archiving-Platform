import os
import re
from typing import List, Dict
from pathlib import Path

from transformers import AutoTokenizer

# ---------------------------
# Helper functions
# ---------------------------

def normalize_text(text: str) -> str:
    """Clean OCR text: remove extra spaces, fix RTL artifacts, normalize line breaks."""
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def count_tokens(text: str, tokenizer) -> int:
    """Count tokens using the specified tokenizer."""
    return len(tokenizer.encode(text, add_special_tokens=False))

def merge_blocks(blocks: List[Dict]) -> Dict:
    """Merge multiple blocks into a single chunk with combined bbox and polygons."""
    all_bboxes = [b['block_bbox'] for b in blocks]
    min_x = min([b[0] for b in all_bboxes])
    min_y = min([b[1] for b in all_bboxes])
    max_x = max([b[2] for b in all_bboxes])
    max_y = max([b[3] for b in all_bboxes])

    all_polygons = [b.get('block_polygon_points', []) for b in blocks]

    return {
        "blocks": blocks,
        "bbox": [min_x, min_y, max_x, max_y],
        "polygons": all_polygons
    }

def split_text_with_overlap(text: str, tokenizer, max_tokens: int, overlap: int) -> List[str]:
    """Split text into chunks with overlap using tokens."""
    tokens = tokenizer.encode(text, add_special_tokens=False)
    chunks = []
    start = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        chunk_tokens = tokens[start:end]
        chunk_text = tokenizer.decode(chunk_tokens)
        chunks.append(chunk_text)
        if end == len(tokens):
            break
        start += max_tokens - overlap  # move start by max_tokens - overlap
    return chunks

# ---------------------------
# Main function
# ---------------------------

def build_chunks(
    ocr_json: Dict,
    document_id: str,
    tokenizer_name: str = "e5",
    max_tokens: int = 500,
    min_tokens: int = 150,
    overlap_ratio: float = 0.2,
    store_polygons: bool = True,
    dry_run: bool = False,
    output_dir: str = "./chunks"
) -> List[Dict]:
    """
    Build per-page, per-chunk JSON ready for Ceph + embedding.
    Returns list of chunk dicts.
    """

    tokenizer_map = {
        "e5": "intfloat/e5-base",
        "m3": "BAAI/bge-m3-small"  # replace with your specific M3
    }

    tokenizer = AutoTokenizer.from_pretrained(tokenizer_map[tokenizer_name])

    pages = {}
    if "page_count" in ocr_json and ocr_json["page_count"]:
        page_count = ocr_json["page_count"]
    else:
        page_count = 1

    # Initialize chunks list
    all_chunks = []

    # Group blocks by page (here per-page)
    page_blocks = {}
    for block in ocr_json.get("parsing_res_list", []):
        page_idx = block.get("page_index", 1) or 1
        page_blocks.setdefault(page_idx, []).append(block)

    for page_num, blocks in page_blocks.items():
        # Sort blocks by order
        blocks_sorted = sorted(
            blocks,
            key=lambda b: (b.get("block_order") is None, b.get("block_order") or 0)
        )

        # Merge consecutive text blocks with paragraph_title
        logical_sections = []
        current_section = []

        for block in blocks_sorted:
            label = block.get("block_label")
            if label in ["text", "paragraph_title"]:
                current_section.append(block)
            else:
                if current_section:
                    logical_sections.append(current_section)
                    current_section = []
        if current_section:
            logical_sections.append(current_section)

        # Build chunks per section
        chunk_index = 1
        for section_blocks in logical_sections:
            merged = merge_blocks(section_blocks)
            section_text = " ".join([normalize_text(b["block_content"]) for b in section_blocks if b.get("block_content")])
            section_tokens = count_tokens(section_text, tokenizer)
            overlap_tokens = int(max_tokens * overlap_ratio)

            if section_tokens <= max_tokens:
                chunks_text = [section_text]
            else:
                chunks_text = split_text_with_overlap(section_text, tokenizer, max_tokens, overlap_tokens)

            for chunk_text in chunks_text:
                chunk_id = f"{document_id}_p{page_num}_c{chunk_index}"
                chunk_data = {
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "page": page_num,
                    "chunk_index": chunk_index,
                    "text": chunk_text,
                    "token_count": count_tokens(chunk_text, tokenizer),
                    "overlap_tokens": overlap_tokens,
                    "block_ids": [b["block_id"] for b in section_blocks],
                    "block_labels": [b["block_label"] for b in section_blocks],
                    "bbox": merged["bbox"],
                    "polygons": merged["polygons"] if store_polygons else [],
                    "page_width": ocr_json.get("width"),
                    "page_height": ocr_json.get("height"),
                    "contains_image_ocr": any(b.get("block_label") == "image" for b in section_blocks)
                }

                if dry_run:
                    print(f"Chunk {chunk_id}: {chunk_data['token_count']} tokens")
                else:
                    out_file = Path(output_dir) / f"{chunk_id}.json"
                    os.makedirs(output_dir, exist_ok=True)
                    with open(out_file, "w", encoding="utf-8") as f:
                        import json
                        json.dump(chunk_data, f, ensure_ascii=False, indent=2)

                all_chunks.append(chunk_data)
                chunk_index += 1

    return all_chunks