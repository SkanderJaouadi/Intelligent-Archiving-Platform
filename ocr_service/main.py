
import gc
import time
import argparse
import torch
from pathlib import Path
from paddleocr import PaddleOCRVL

# ==========================================================
# Supported Inputs
# ==========================================================

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf", ".tif", ".tiff"}

# ==========================================================
# MEMORY CLEANUP
# ==========================================================

def release_memory():
    """Force GPU and CPU memory release to prevent fragmentation / OOM."""
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.synchronize()

# ==========================================================
# MAIN OCR PIPELINE
# ==========================================================

def run_ocr(input_path: str, output_root: str = "ocr_output",
            draw_layout: bool = False, merge_tables: bool = False,
            pipeline=None):
    """
    Runs PaddleOCR-VL on a single document with memory-efficient handling.
    """
    if pipeline is None:
        raise ValueError("Pipeline must be provided")

    input_path = Path(input_path)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if input_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{input_path.suffix}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    input_name = input_path.stem
    output_dir = Path(output_root) / input_name
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n--- Processing: {input_name} ---")
    start = time.time()

    # 1. Predict
    raw_results = pipeline.predict(str(input_path), return_cls=True)

    # 2. Restructure pages 
    structured_output = pipeline.restructure_pages(
        raw_results,
        merge_tables=merge_tables,
        relevel_titles=True,
        concatenate_pages=True,
    )

    elapsed = time.time() - start
    print(f"Inference time: {elapsed:.2f}s")

    # 3. Save and release each result immediately
    for res in structured_output:
        res.save_to_json(save_path=str(output_dir))
        res.save_to_markdown(save_path=str(output_dir))
        if draw_layout:
            res.save_to_img(save_path=str(output_dir))
        del res  

    # 4. Post-document memory cleanup
    release_memory()

    print(f"Done! Results saved to: {output_dir}")
    return {"output_dir": str(output_dir), "processing_time": elapsed}

# ==========================================================
# CLI ENTRY
# ==========================================================

def main():
    parser = argparse.ArgumentParser(description="PaddleOCR-VL Document Processor")
    parser.add_argument("--input",       required=True,        help="Path to a single input file (image or PDF)")
    parser.add_argument("--output",      default="ocr_output", help="Output directory (default: ocr_output)")
    parser.add_argument("--layout",      action="store_true",  help="Save layout visualization images (default: off)")
    parser.add_argument("--merge-layout",action="store_true",help="Merge adjacent layout blocks for cleaner structure (default: off)")   
    args = parser.parse_args()

    try:
        # Initialize pipeline ONCE
        pipeline = PaddleOCRVL(
            use_doc_orientation_classify=True,
            use_doc_unwarping=True,
            use_layout_detection=True,
            use_ocr_for_image_block=True,
            format_block_content=True,   
            merge_layout_blocks=args.merge_layout,   
        )

        run_ocr(
            input_path=args.input,
            output_root=args.output,
            draw_layout=args.layout,
            merge_tables=args.merge_tables,
            pipeline=pipeline,
        )

        print("\nProcessing completed successfully!")

    except (FileNotFoundError, ValueError) as e:
        print(f"\n[ERROR] {e}")
    except Exception as e:
        print(f"\n[UNEXPECTED ERROR] {e}")
        raise

if __name__ == "__main__":
    main()