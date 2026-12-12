"""Single-receipt OCR -> fields -> pairing -> classification service."""
from dataclasses import dataclass
from pathlib import Path
import os
import time
from zipfile import BadZipFile

from PIL import Image, ImageOps, UnidentifiedImageError
import numpy as np

from receipt_assembly import APP_SCHEMA, assemble, apply_classifications
from receipt_classifier import load_classifier, model_schema
from receipt_ocr import OCRConfig, adapt_paddle_result, create_paddle_engine, dump_json, load_field_predictor
from receipt_preprocessing import prepare_image

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    data_dir: Path = ROOT / "runs" / "web"
    layout_model: Path = ROOT / "models" / "layoutlmv3_receipts_v3_model.zip"
    classifier_model: Path = ROOT / "models" / "distilbert_items_v1_1.zip"
    model_cache: Path = ROOT / "models" / "web_cache"
    classifier_schema: str = "auto"
    device: str = "auto"
    max_upload_bytes: int = 20 * 1024 * 1024
    max_pending: int = 8
    origins: tuple = ("http://127.0.0.1:5173", "http://localhost:5173",
                      "http://127.0.0.1:4173", "http://localhost:4173")

    @classmethod
    def from_env(cls):
        def path(name, default):
            value = Path(os.environ.get(name, str(default)))
            return value if value.is_absolute() else ROOT / value
        defaults = cls()
        preferred = next((candidate for name in ("distilbert_items_v5_aug", "distilbert_items_v7_aug",
                                                  "distilbert_items_v12_s443")
                          for candidate in (ROOT / "models" / name, ROOT / "models" / (name + ".zip"))
                          if candidate.exists()), defaults.classifier_model)
        return cls(data_dir=path("SNAP_DATA_DIR", defaults.data_dir),
                   layout_model=path("SNAP_LAYOUT_MODEL", defaults.layout_model),
                   classifier_model=path("SNAP_CLASSIFIER_MODEL", preferred),
                   model_cache=path("SNAP_MODEL_CACHE", defaults.model_cache),
                   classifier_schema=os.environ.get("SNAP_CLASSIFIER_SCHEMA", "auto"),
                   device=os.environ.get("SNAP_DEVICE", "auto"),
                   origins=tuple(s.strip() for s in os.environ.get("SNAP_CORS_ORIGINS", ",".join(defaults.origins)).split(",") if s.strip()))


def prepare_preview(source, destination, preprocessing="original"):
    """Save the exact EXIF-corrected/rendered RGB canvas used for inference."""
    source = Path(source)
    try:
        if source.suffix == ".pdf":
            import pymupdf
            with pymupdf.open(source) as document:
                if document.needs_pass:
                    raise ValueError("Password-protected PDFs are not supported.")
                if len(document) != 1:
                    raise ValueError("Upload a one-page PDF, or upload each receipt as a separate image.")
                page = document[0]
                if page.rect.width * page.rect.height * (200 / 72) ** 2 > 40_000_000:
                    raise ValueError("The rendered PDF exceeds 40 megapixels.")
                pix = page.get_pixmap(dpi=200, colorspace=pymupdf.csRGB, alpha=False)
                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        else:
            if source.suffix in {".heic", ".heif"}:
                from pillow_heif import register_heif_opener
                register_heif_opener()
            with Image.open(source) as original:
                if original.width * original.height > 40_000_000:
                    raise ValueError("The image exceeds 40 megapixels. Upload a smaller copy.")
                if getattr(original, "n_frames", 1) != 1:
                    raise ValueError("Upload one image at a time.")
                if original.format not in {"JPEG", "PNG", "HEIF"}:
                    raise ValueError("Choose a valid JPG, PNG, HEIC or PDF file.")
                image = ImageOps.exif_transpose(original).convert("RGB")
        image = prepare_image(image, preprocessing)
        if image.width * image.height > 40_000_000:
            raise ValueError("The prepared image exceeds 40 megapixels. Choose Original or a smaller image.")
        image.save(destination, format="PNG")
        return list(image.size)
    except (UnidentifiedImageError, OSError, RuntimeError, Image.DecompressionBombError) as error:
        raise ValueError("The file could not be decoded. Choose a valid JPG, PNG, HEIC or PDF.") from error


class ReceiptPipeline:
    def __init__(self, settings):
        self.settings = settings
        self.ocr = self.fields = self.classifier = None
        self.field_meta = self.classifier_meta = None
        self.postprocessor = None
        self.schema = None

    def check(self):
        missing = []
        for name, path in (("LayoutLMv3", self.settings.layout_model), ("DistilBERT", self.settings.classifier_model)):
            if not path.exists():
                missing.append(f"{name} model is missing; configure its SNAP_*_MODEL path.")
        if self.settings.classifier_model.exists():
            try:
                self.schema = model_schema(self.settings.classifier_model, self.settings.classifier_schema)
            except (ValueError, OSError, KeyError, BadZipFile) as error:
                missing.append(str(error))
        if self.schema == APP_SCHEMA:
            for asset in ("data/brand_table/brands.json", "data/store_types/store_keywords_learned.json",
                          "data/classification_v3_space/word_counts.json"):
                if not (ROOT / asset).is_file():
                    missing.append(f"Post-processing asset is missing: {asset}")
        return missing

    def __call__(self, job_dir, metadata, report):
        missing = self.check()
        if missing:
            raise ValueError(" ".join(missing))
        # No downloads or heavy imports on API startup. Models load once in the
        # serial worker, which also avoids concurrent GPU/OCR access.
        os.environ.setdefault("USE_TF", "0")
        os.environ.setdefault("USE_FLAX", "0")
        elapsed, started = {}, time.perf_counter()
        report("ocr")
        if self.ocr is None:
            self.ocr = create_paddle_engine(OCRConfig())
        image_path = job_dir / "preview.png"
        with Image.open(image_path) as image:
            raw = list(self.ocr.predict(input=np.asarray(image.convert("RGB"))[:, :, ::-1].copy(),
                                       use_doc_orientation_classify=False, use_doc_unwarping=False,
                                       use_textline_orientation=False, return_word_box=True))
        if len(raw) != 1:
            raise ValueError("OCR returned an unexpected number of images.")
        ocr = adapt_paddle_result(raw[0], metadata["image_size"])
        dump_json(job_dir / "ocr.json", ocr)
        elapsed["ocr"] = time.perf_counter() - started
        report("fields")
        started = time.perf_counter()
        if self.fields is None:
            self.fields, self.field_meta = load_field_predictor(self.settings.layout_model,
                                                              self.settings.model_cache, self.settings.device)
        tokens = []
        if ocr["units"]:
            for prediction in self.fields(image_path, ocr["units"]):
                unit = ocr["units"][prediction["ocr_region_id"]]
                tokens.append({**prediction, "line_id": unit["line_id"], "ocr_score": unit["recognition_score"],
                               "needs_review": unit.get("needs_review", False)})
        dump_json(job_dir / "fields.json", {"tokens": tokens, "model": self.field_meta})
        elapsed["fields"] = time.perf_counter() - started
        report("pairing")
        started = time.perf_counter()
        receipt = assemble(tokens, metadata["image_size"], metadata["job_id"], metadata["image_url"],
                           metadata["file_name"], metadata["file_type"], ocr=ocr)
        if not ocr["units"]:
            receipt["warnings"].append("No readable text was found. Try a clearer image or enter the receipt manually.")
        elif ocr["needs_review"]:
            receipt["warnings"].append("Some OCR text or coordinates need review. Check the original image for missing items.")
        elapsed["pairing"] = time.perf_counter() - started
        report("classification")
        started = time.perf_counter()
        if self.classifier is None:
            self.classifier, self.classifier_meta = load_classifier(self.settings.classifier_model,
                                                                  self.settings.model_cache, self.settings.device)
        names = [i["original_name"] for i in receipt["items"]]
        predictions = self.classifier(names)
        adjusted = None
        if self.schema == APP_SCHEMA:
            if self.postprocessor is None:
                from receipt_postprocess import ReceiptPostprocessor
                self.postprocessor = ReceiptPostprocessor()
            adjusted = self.postprocessor(receipt["store"], names, predictions)
        apply_classifications(receipt, predictions, self.schema, adjusted)
        elapsed["classification"] = time.perf_counter() - started
        receipt["inference"] = {"elapsed_seconds": elapsed, "layoutlmv3": self.field_meta,
                                "classifier": self.classifier_meta, "pairing": "text_geometry_evidence_v6",
                                "preprocessing": metadata.get("preprocessing", "original"),
                                "postprocessing": "brand_and_context_v1_learned_keywords" if adjusted is not None else "unavailable_legacy_model"}
        return receipt
