"""
main.py — CLI entry point for the OCR Service
----------------------------------------------
Loads the PaddleOCR-VL pipeline ONCE, then processes one or more files.
All OCR logic lives in ocr.py — this file only handles argument parsing
and user-facing output.

Usage examples
--------------
# Single file
poetry run python main.py --input document.pdf

# Single file with layout images
poetry run python main.py --input scan.jpg --layout

# Multiple files in one shot (pipeline loaded once)
poetry run python main.py --input a.pdf b.png c.jpg

# Full options
poetry run python main.py \
    --input ./docs/invoice.pdf \
    --output ./results \
    --layout \
    --merge-tables \
    --merge-layout
"""

import sys
import logging
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Load .env BEFORE any paddle/ocr import (sets PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK etc.)
load_dotenv()

from ocr import OCRPipeline  # noqa: E402  (must come after load_dotenv)

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ==============================================================================
# Argument Parser
# ==============================================================================

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ocr-service",
        description="PaddleOCR-VL Document Processor — extracts structured text from images and PDFs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  poetry run python main.py --input scan.pdf
  poetry run python main.py --input a.pdf b.png --output ./out --layout
  poetry run python main.py --input invoice.jpg --merge-tables --merge-layout
""",
    )

    parser.add_argument(
        "--input",
        required=True,
        nargs="+",
        metavar="FILE",
        help="One or more input files (images or PDFs). The pipeline is loaded once for all.",
    )
    parser.add_argument(
        "--output",
        default="ocr_output",
        metavar="DIR",
        help="Root output directory (default: ocr_output).",
    )
    parser.add_argument(
        "--layout",
        action="store_true",
        help="Save layout visualisation images alongside JSON/Markdown.",
    )
    parser.add_argument(
        "--merge-tables",
        action="store_true",
        help="Merge tables that span multiple pages.",
    )
    parser.add_argument(
        "--merge-layout",
        action="store_true",
        help="Merge adjacent layout blocks for cleaner document structure.",
    )

    return parser


# ==============================================================================
# Main
# ==============================================================================

def main() -> int:
    """
    Entry point. Returns exit code: 0 = success, 1 = partial failure, 2 = fatal.
    """
    parser = build_parser()
    args = parser.parse_args()

    input_files = [Path(p) for p in args.input]

    # ── Pre-flight: validate all paths before loading the (heavy) model ────────
    missing = [p for p in input_files if not p.exists()]
    if missing:
        for p in missing:
            logger.error("File not found: %s", p)
        return 2

    # ── Load pipeline ONCE ─────────────────────────────────────────────────────
    logger.info("Initializing pipeline …")
    try:
        pipeline = OCRPipeline(merge_layout_blocks=args.merge_layout)
    except Exception as exc:
        logger.error("Failed to initialize pipeline: %s", exc)
        return 2

    # ── Process all files ──────────────────────────────────────────────────────
    if len(input_files) == 1:
        results = [pipeline.process(
            input_files[0],
            output_root=args.output,
            draw_layout=args.layout,
            merge_tables=args.merge_tables,
        )]
        results[0]["input"] = str(input_files[0])
    else:
        results = pipeline.process_batch(
            input_files,
            output_root=args.output,
            draw_layout=args.layout,
            merge_tables=args.merge_tables,
        )

    # ── Report ─────────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print(f"  Processed {len(results)} file(s)")
    print("=" * 60)

    errors = 0
    total_time = 0.0
    for r in results:
        if "error" in r:
            errors += 1
            print(f"  [ERROR] {r['input']}")
            print(f"          Error: {r['error']}")
        else:
            total_time += r.get("processing_time", 0)
            print(f"  [OK]    {r['input']}")
            print(f"          Output : {r['output_dir']}")
            print(f"          Time   : {r['processing_time']:.2f}s")

    print("-" * 60)
    print(f"  Total time : {total_time:.2f}s   |   Errors: {errors}/{len(results)}")
    print("=" * 60 + "\n")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())