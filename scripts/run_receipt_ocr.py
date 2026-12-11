"""Run PaddleOCR and optional trained LayoutLMv3 on a PDF, image, or image directory."""
import argparse
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from receipt_ocr import run_pipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="PDF, image, or directory of images sorted by filename")
    parser.add_argument("--model", type=Path, help="Saved model directory or Colab export ZIP")
    parser.add_argument("--model-cache", type=Path, default=Path("models/ocr_model_cache"))
    parser.add_argument("--ocr-only", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("runs") / datetime.now().strftime("ocr_%Y%m%d_%H%M%S"))
    parser.add_argument("--pages", type=int, nargs="+", help="1-based PDF pages or sorted directory image indices; omitted = all")
    parser.add_argument("--resume-from", type=Path, help="Reuse completed pages from a previous run in a new output directory")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--rotation", type=int, choices=(0, 90, 180, 270), default=0)
    parser.add_argument("--layout-device", default="auto", choices=("auto", "cpu", "cuda"))
    args = parser.parse_args()
    if args.ocr_only == (args.model is not None):
        parser.error("Supply either --model PATH or --ocr-only")
    summary = run_pipeline(args.input, args.output, model_path=args.model, page_numbers=args.pages,
                           model_cache_dir=args.model_cache, dpi=args.dpi,
                           rotation=args.rotation, layout_device=args.layout_device, resume_from=args.resume_from)
    print(f"Saved {len(summary['pages'])} pages to {args.output.resolve()}")


if __name__ == "__main__":
    main()
