import time
import argparse
from pathlib import Path
from paddleocr import PaddleOCRVL

# ==========================================================
# Supported Inputs
# ==========================================================

SUPPORTED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".pdf", ".tif", ".tiff",
}

# ==========================================================
# MAIN OCR PIPELINE
# ==========================================================

def run_ocr(
    input_path: str,
    output_root: str = "ocr_output",
    draw_layout: bool = True,
    merge_tables: bool = False,
):
    """
    Runs PaddleOCR-VL with mandatory concatenation and title re-leveling.
    """
    input_path = Path(input_path)
    input_name = input_path.stem

    output_dir = Path(output_root) / input_name
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n--- Processing: {input_name} ---")
    print("Loading PaddleOCR-VL model...")

    pipeline = PaddleOCRVL(
        use_doc_orientation_classify=True,
        use_doc_unwarping=True,
        use_layout_detection=True,
        use_ocr_for_image_block=True
    )

    print("Running prediction...")
    start = time.time()

    # 1. Generate raw predictions for all pages
    raw_results = pipeline.predict(str(input_path), return_cls=True)
    pages_res = list(raw_results)

    # 2. Apply advanced restructuring
    print(f"Restructuring (Merge Tables: {merge_tables}, Relevel Titles: True)...")
    
    structured_output = pipeline.restructure_pages(
        pages_res,
        merge_tables=merge_tables,
        relevel_titles=True, 
        concatenate_pages=True
    )

    elapsed = time.time() - start
    print(f"Inference time: {elapsed:.2f}s")

    # 3. Save the results
    print("Saving merged structured outputs...")
    for res in structured_output:
        res.save_to_json(save_path=str(output_dir))
        res.save_to_markdown(save_path=str(output_dir))

        if draw_layout:
            print("Saving visualization images...")
            res.save_to_img(save_path=str(output_dir))

    print(f"Done! Results saved to: {output_dir}")

    return {
        "output_dir": str(output_dir),
        "processing_time": elapsed,
    }

# ==========================================================
# INPUT COLLECTION
# ==========================================================

def collect_inputs(input_path: str):
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input not found: {input_path}")
    if path.is_file():
        return [path]
    
    files = [f for f in path.rglob("*") if f.suffix.lower() in SUPPORTED_EXTENSIONS]
    if not files:
        raise ValueError("No supported documents found.")
    return sorted(files)

# ==========================================================
# CLI ENTRY
# ==========================================================

def main():
    parser = argparse.ArgumentParser(description="PaddleOCR-VL Document Processor")

    parser.add_argument("--input", required=True, help="Input image / PDF or folder")
    parser.add_argument("--output", default="ocr_output", help="Output directory")
    parser.add_argument("--no-layout", action="store_true", help="Disable visualization images")
    parser.add_argument("--merge-tables", action="store_true", help="Enable table merging across pages")

    args = parser.parse_args()

    try:
        inputs = collect_inputs(args.input)
        print(f"\nFound {len(inputs)} document(s) to process.")

        for idx, file in enumerate(inputs, start=1):
            print(f"\n[{idx}/{len(inputs)}]")
            run_ocr(
                input_path=str(file),
                output_root=args.output,
                draw_layout=not args.no_layout,
                merge_tables=args.merge_tables
            )

        print("\nBatch completed successfully!")

    except Exception as e:
        print(f"\n[ERROR] {e}")

if __name__ == "__main__":
    main()