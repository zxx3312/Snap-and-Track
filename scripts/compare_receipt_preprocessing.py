"""Compare explicit image variants with the same OCR and field model weights.

This produces development diagnostics, not accuracy on an unseen evaluation set.
Run: python scripts/compare_receipt_preprocessing.py IMAGE... --output runs/compare
"""
import argparse
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from receipt_assembly import assemble
from receipt_ocr import OCRConfig, adapt_paddle_result, create_paddle_engine, dump_json, load_field_predictor
from receipt_preprocessing import prepare_image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profiles", nargs="+", default=["original", "contrast", "padded", "upscale"])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    engine = create_paddle_engine(OCRConfig())
    predictor, meta = load_field_predictor(ROOT / "models/layoutlmv3_receipts_v3_model.zip", ROOT / "models/web_cache", "cpu")
    summary = []
    for image_path in args.images:
        for profile in args.profiles:
            directory = args.output / image_path.stem / profile
            directory.mkdir(parents=True, exist_ok=True)
            with Image.open(image_path) as image:
                image = prepare_image(ImageOps.exif_transpose(image), profile)
            path = directory / "preview.png"
            image.save(path)
            start = time.perf_counter()
            raw = list(engine.predict(input=np.asarray(image)[:, :, ::-1].copy(), use_doc_orientation_classify=False,
                                      use_doc_unwarping=False, use_textline_orientation=False, return_word_box=True))
            ocr = adapt_paddle_result(raw[0], image.size)
            tokens = []
            if ocr["units"]:
                for prediction in predictor(path, ocr["units"]):
                    unit = ocr["units"][prediction["ocr_region_id"]]
                    tokens.append({**prediction, "line_id": unit["line_id"], "ocr_score": unit["recognition_score"],
                                   "needs_review": unit.get("needs_review", False)})
            receipt = assemble(tokens, image.size, image_path.stem, "http://localhost/preview", image_path.name, "image/png", ocr)
            dump_json(directory / "ocr.json", ocr)
            dump_json(directory / "fields.json", {"tokens": tokens, "model": meta})
            dump_json(directory / "receipt.json", receipt)
            row = {"image": str(image_path), "profile": profile, "size": list(image.size),
                   "seconds": round(time.perf_counter() - start, 2), "words": len(tokens),
                   "unpositioned_words": len(ocr["rejected_words"]),
                   "mean_line_score": round(sum(l["recognition_score"] for l in ocr["lines"]) / max(1, len(ocr["lines"])), 4),
                   "summary": {k: receipt[k] for k in ("store", "date", "subtotal_cents", "tax_cents", "tip_cents", "service_charge_cents", "total_cents")},
                   "items": [{"name": i["name"], "price_cents": i["price_cents"]} for i in receipt["items"]]}
            summary.append(row)
            dump_json(args.output / "comparison.json", {"purpose": "development diagnostics; scores are not accuracy", "model": meta, "runs": summary})
            print(f"{image_path.name} / {profile}: {len(tokens)} words, {row['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
