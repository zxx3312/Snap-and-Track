"""PaddleOCR 3.3 -> LayoutLMv3 inference. No downloads happen on import.

Outputs are OCR observations and predicted field candidates, NOT annotated
ground truth, item/price associations, expense categories, or accuracy scores.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath
from collections.abc import Mapping
import csv
import hashlib
import json
import math
import os
import re
import shutil
import time
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw, ImageOps


@dataclass(frozen=True)
class OCRConfig:
    detection_model: str = "PP-OCRv5_mobile_det"
    recognition_model: str = "en_PP-OCRv5_mobile_rec"
    device: str = "cpu"
    cpu_threads: int = 4
    detection_max_side: int = 2560
    recognition_threshold: float = 0.0
    detection_model_dir: str | None = None
    recognition_model_dir: str | None = None


def dump_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_paddle_engine(config=OCRConfig()):
    os.environ.setdefault("USE_TF", "0")
    os.environ.setdefault("USE_FLAX", "0")
    from paddleocr import PaddleOCR

    if not 0 <= config.recognition_threshold <= 1:
        raise ValueError("recognition_threshold must be between 0 and 1")
    # Explicit models/settings avoid version-dependent defaults and frame changes.
    return PaddleOCR(
        text_detection_model_name=config.detection_model,
        text_recognition_model_name=config.recognition_model,
        text_detection_model_dir=_cached_ocr_model(config.detection_model, config.detection_model_dir),
        text_recognition_model_dir=_cached_ocr_model(config.recognition_model, config.recognition_model_dir),
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        return_word_box=True,
        text_rec_score_thresh=config.recognition_threshold,
        text_det_limit_type="max",
        text_det_limit_side_len=config.detection_max_side,
        device=config.device,
        cpu_threads=config.cpu_threads,
        enable_mkldnn=False,
    )


def _cached_ocr_model(name, explicit_directory):
    # PaddleX 3.3 probes hosts even for cached named models. Explicit local paths
    # let repeat runs work offline after the initial public-weight download.
    cache = Path(os.environ.get("PADDLE_PDX_CACHE_HOME", str(Path.home() / ".paddlex")))
    candidate = Path(explicit_directory) if explicit_directory else cache / "official_models" / name
    complete = all((candidate / asset).is_file() for asset in ("inference.json", "inference.pdiparams", "inference.yml"))
    if explicit_directory and not complete:
        raise ValueError(f"Incomplete local OCR model: {candidate}")
    return str(candidate) if complete else None


def _page_selection(page_numbers, total):
    pages = list(range(1, total + 1)) if page_numbers is None else list(page_numbers)
    if not pages or any(type(p) is not int or p < 1 or p > total for p in pages):
        raise ValueError(f"Page numbers must be nonempty 1-based integers in 1..{total}")
    if len(set(pages)) != len(pages):
        raise ValueError("Duplicate page numbers are not allowed")
    return pages


def iter_receipt_images(input_path, destination, page_numbers=None, dpi=300, rotation=0):
    """Render one PDF page at a time; save the exact RGB canvas used by both models.

    PDF rendering preserves placements/crops/rotation. EXIF orientation is applied
    once for image inputs. Optional rotation is counterclockwise, before OCR.
    """
    source, destination = Path(input_path), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(source)
    if rotation not in (0, 90, 180, 270):
        raise ValueError("rotation must be 0, 90, 180, or 270")
    if not 72 <= dpi <= 600:
        raise ValueError("dpi must be between 72 and 600")
    destination.mkdir(parents=True, exist_ok=True)
    seen = {}

    def save(image, number):
        image = image.convert("RGB")
        if rotation:
            image = image.rotate(rotation, expand=True)
        output = destination / f"page_{number:04d}.png"
        if output.exists():
            raise FileExistsError(output)
        image.save(output)
        digest = hashlib.sha256(f"{image.size}".encode() + image.tobytes()).hexdigest()
        duplicate = seen.get(digest)
        seen.setdefault(digest, number)
        return {"page": number, "image_path": str(output), "image_size": list(image.size),
                "image_sha256": digest, "duplicate_of_page": duplicate, "rotation_ccw": rotation}

    if source.suffix.lower() == ".pdf":
        import pymupdf

        with pymupdf.open(source) as doc:
            if doc.needs_pass:
                raise ValueError("Password-protected PDF is not supported")
            pages = _page_selection(page_numbers, len(doc))
            for number in pages:
                page = doc[number - 1]
                if page.rect.width * page.rect.height * (dpi / 72) ** 2 > 40_000_000:
                    raise ValueError(f"Page {number} exceeds 40 megapixels; lower dpi")
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                yield save(image, number)
    else:
        _page_selection(page_numbers, 1)
        with Image.open(source) as image:
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Use a PDF for multi-page inputs, or separate image files")
            yield save(ImageOps.exif_transpose(image), 1)


def _pixel_box(raw, width, height):
    coords = np.asarray(raw, dtype=float)
    if coords.shape == (4, 2):
        coords = np.array([coords[:, 0].min(), coords[:, 1].min(),
                           coords[:, 0].max(), coords[:, 1].max()])
    if coords.shape != (4,) or not np.isfinite(coords).all():
        raise ValueError("Expected a finite xyxy box or four-point polygon")
    x0, y0, x1, y1 = coords.tolist()
    if x1 <= x0 or y1 <= y0:
        raise ValueError("Degenerate/inverted OCR box")
    if min(x0, y0) < -3 or x1 > width + 3 or y1 > height + 3:
        raise ValueError("OCR coordinates fall outside the input canvas; check orientation/resize")
    box = [max(0, math.floor(x0)), max(0, math.floor(y0)),
           min(width, math.ceil(x1)), min(height, math.ceil(y1))]
    if box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError("OCR box is empty after clipping")
    return box


def _project_paddle_word_box(raw, line_polygon):
    """Map PaddleX 3.3's horizontal word spans onto the detected line quad.

    cal_ocr_word_box uses line[0].y and line[2].y for EVERY word. On a
    sloped line these can coincide or invert. Its x positions still encode
    fractions of the top edge; project those fractions along both line edges.
    Already projected/non-native geometry is left unchanged.
    """
    quad, box = np.asarray(line_polygon, dtype=float), np.asarray(raw, dtype=float)
    if quad.shape != (4, 2) or not np.isfinite(quad).all():
        return raw
    if box.shape == (4, 2):
        # Native Paddle boxes are axis-aligned, even when the line is sloped.
        if not (np.allclose(box[0, 1], box[1, 1]) and np.allclose(box[2, 1], box[3, 1])
                and np.allclose(box[0, 0], box[3, 0]) and np.allclose(box[1, 0], box[2, 0])):
            return raw
        x0, y0, x1, y1 = box[0, 0], box[0, 1], box[2, 0], box[2, 1]
    elif box.shape == (4,):
        x0, y0, x1, y1 = box
    else:
        return raw
    if not np.isfinite(box).all():
        return raw  # _pixel_box reports the invalid geometry.
    # xyxy exports may have sorted the original y endpoints.
    if not np.allclose(sorted((y0, y1)), sorted((quad[0, 1], quad[2, 1])), atol=1):
        return raw
    edge_width = quad[1, 0] - quad[0, 0]
    if edge_width <= 0:
        raise ValueError("Unsupported vertical/reversed word geometry; rotate the input before OCR")
    left, right = (x0 - quad[0, 0]) / edge_width, (x1 - quad[0, 0]) / edge_width
    if not (-0.02 <= left < right <= 1.02):
        raise ValueError("Paddle word span falls outside its detected line")
    left, right = max(0, left), min(1, right)
    top = lambda t: quad[0] + t * (quad[1] - quad[0])
    bottom = lambda t: quad[3] + t * (quad[2] - quad[3])
    return np.array([top(left), top(right), bottom(right), bottom(left)])


def adapt_paddle_result(result, image_size):
    """Normalize PaddleOCR 3.x dict/Result/JSON into word boxes in pixel space.

    Paddle word scores are not independent probabilities: each word inherits its
    recognized LINE's score, recorded explicitly as recognition_score_level.
    Missing word geometry fails loudly instead of silently using line geometry.
    """
    if isinstance(result, str):
        result = json.loads(result)
    elif not isinstance(result, Mapping):
        result = result.json
        if isinstance(result, str):
            result = json.loads(result)
    if "res" in result:
        result = result["res"]
    if not isinstance(result, Mapping):
        raise ValueError("Expected PaddleOCR 3.x result mapping")
    settings = result.get("model_settings", {})
    if settings.get("use_doc_preprocessor") or settings.get("use_textline_orientation"):
        raise ValueError("OCR preprocessing/orientation must be disabled to preserve coordinates")
    texts = result.get("rec_texts")
    scores = result.get("rec_scores")
    polygons = result.get("rec_polys")
    if polygons is None:
        polygons = result.get("rec_boxes")
    if texts is None or scores is None or polygons is None:
        raise ValueError("Missing rec_texts/rec_scores/rec_polys in PaddleOCR result")
    if not len(texts) == len(scores) == len(polygons):
        raise ValueError("OCR line arrays have different lengths")
    width, height = image_size
    lines, units = [], []
    if not len(texts):
        return {"lines": [], "units": [], "geometry": "word", "image_size": [width, height]}
    word_texts = result.get("text_word")
    # The native polygons retain y endpoints even if the flattened xyxy box
    # degenerates/inverts on a sloped text line.
    word_boxes = result.get("text_word_region")
    if word_boxes is None:
        word_boxes = result.get("text_word_boxes")
    if word_texts is None or word_boxes is None:
        raise ValueError("Word boxes missing; use pinned PaddleOCR 3.3.2 with return_word_box=True")
    if not len(word_texts) == len(word_boxes) == len(texts):
        raise ValueError("Word/line arrays have different lengths")
    for line_id, (text, score, polygon, words, boxes) in enumerate(
            zip(texts, scores, polygons, word_texts, word_boxes)):
        score = float(score)
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Invalid OCR confidence")
        if len(words) != len(boxes):
            raise ValueError("Word text/box lengths differ")
        line = {"line_id": line_id, "text": str(text), "box": _pixel_box(polygon, width, height),
                "recognition_score": score}
        lines.append(line)
        atoms = []
        for word_index, (word, box) in enumerate(zip(words, boxes)):
            if not str(word).strip():
                continue
            projected = _project_paddle_word_box(box, polygon)
            atoms.append({"text": str(word).strip(), "box": _pixel_box(projected, width, height),
                          "native_paddle_box": np.asarray(box).tolist()})
        # Paddle separates punctuation (e.g. 3 / . / 48). Restore the exact
        # whitespace-delimited OCR words used in training, unioning their boxes.
        # Never infer missing characters or fabricate boundaries inside an atom.
        merged = _whitespace_words(str(text), atoms)
        line["word_alignment"] = "whitespace_words" if merged is not None else "paddle_tokens_unmerged"
        line["paddle_word_tokens"] = atoms
        line_units = []
        for word_index, atom in enumerate(merged if merged is not None else atoms):
            unit = {"unit_id": len(units), "line_id": line_id, "word_index": word_index,
                    "text": atom["text"], "box": atom["box"],
                    "recognition_score": score, "recognition_score_level": "line"}
            units.append(unit)
            line_units.append(unit)
        if str(text).strip() and not line_units:
            raise ValueError("Nonempty OCR line has no word boxes")
    return {"lines": lines, "units": units, "geometry": "word", "image_size": [width, height]}


def _whitespace_words(line_text, atoms):
    targets = re.findall(r"\S+", line_text)
    if "".join(targets) != "".join(atom["text"] for atom in atoms):
        return None
    output, index = [], 0
    for target in targets:
        parts, assembled = [], ""
        while index < len(atoms) and len(assembled) < len(target):
            parts.append(atoms[index])
            assembled += atoms[index]["text"]
            index += 1
        if assembled != target:
            return None
        boxes = [p["box"] for p in parts]
        output.append({"text": target, "box": [min(b[0] for b in boxes), min(b[1] for b in boxes),
                                               max(b[2] for b in boxes), max(b[3] for b in boxes)]})
    return output


def resolve_model_directory(model_path, cache_dir):
    """Read only model assets from the user's export ZIP; never execute its code/pickle."""
    source = Path(model_path)
    if source.is_dir():
        directory = source if (source / "config.json").is_file() else source / "model"
        if not (directory / "model.safetensors").is_file() or not (directory / "config.json").is_file():
            raise ValueError("Expected a saved LayoutLMv3 config.json and model.safetensors")
        return directory
    if not source.is_file() or source.suffix.lower() != ".zip":
        raise FileNotFoundError(f"Supply a trained model directory or export ZIP: {source}")
    archive_hash = sha256_file(source)
    directory = Path(cache_dir) / archive_hash[:20]
    marker = directory / "verified_archive.json"
    if marker.is_file():
        saved = json.loads(marker.read_text(encoding="utf-8"))
        if saved["archive_sha256"] == archive_hash and all(
                (directory / name).is_file() and sha256_file(directory / name) == digest
                for name, digest in saved["files"].items()):
            return directory
        raise ValueError("Cached model assets changed; choose a fresh model-cache directory")
    allowed = {"config.json", "model.safetensors", "preprocessor_config.json", "tokenizer_config.json",
               "tokenizer.json", "special_tokens_map.json", "vocab.json", "merges.txt", "added_tokens.json"}
    required = {"config.json", "model.safetensors", "preprocessor_config.json",
                "tokenizer_config.json", "vocab.json", "merges.txt"}
    with ZipFile(source) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError("Duplicate ZIP member names")
        roots = [n[:-len("config.json")] for n in names if PurePosixPath(n).name == "config.json"
                 and n[:-len("config.json")] + "model.safetensors" in names]
        if len(roots) != 1:
            raise ValueError("ZIP must contain exactly one saved safetensors model")
        prefix = roots[0]
        if not all(prefix + name in names for name in required):
            raise ValueError("ZIP is missing required model/processor/tokenizer files")
        directory.mkdir(parents=True, exist_ok=True)
        hashes = {}
        for name in sorted(allowed):
            member = prefix + name
            if member not in names:
                continue
            # Destination uses the fixed allowlist, never an untrusted ZIP path.
            with archive.open(member) as src, (directory / name).open("wb") as dst:
                shutil.copyfileobj(src, dst)
            hashes[name] = sha256_file(directory / name)
        if "model_manifest.json" in names:
            manifest = json.loads(archive.read("model_manifest.json"))
            expected = manifest.get("weights_sha256")
            if expected and hashes["model.safetensors"] != expected:
                raise ValueError("Model weight SHA-256 does not match export manifest")
        dump_json(marker, {"archive_sha256": archive_hash, "files": hashes})
    return directory


def load_field_predictor(model_path, cache_dir, device="auto"):
    os.environ.setdefault("USE_TF", "0")
    os.environ.setdefault("USE_FLAX", "0")
    import torch
    from transformers import AutoProcessor, LayoutLMv3ForTokenClassification
    from receipt_layoutlmv3 import LABELS, predict_ocr_words

    directory = resolve_model_directory(model_path, cache_dir)
    processor = AutoProcessor.from_pretrained(directory, apply_ocr=False, local_files_only=True)
    model = LayoutLMv3ForTokenClassification.from_pretrained(directory, local_files_only=True,
                                                            use_safetensors=True)
    if [model.config.id2label[i] for i in range(len(LABELS))] != LABELS:
        raise ValueError("Model field schema does not match this project's LayoutLMv3 schema")
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device).eval()

    def predict(image_path, units):
        return predict_ocr_words(model, processor, image_path,
                                 [u["text"] for u in units], [u["box"] for u in units],
                                 box_space="pixels")

    metadata = {"directory": str(directory), "weights_sha256": sha256_file(directory / "model.safetensors"),
                "device": str(device), "apply_ocr": False, "labels": LABELS}
    return predict, metadata


def field_spans(tokens):
    """Join adjacent same-label words on an OCR line; retain candidates, no price pairing."""
    spans = []
    for token in tokens:
        label = token["label"]
        if label == "O":
            # Preserve the boundary even if another same-label span follows.
            spans.append({"label": "O"})
            continue
        if spans and spans[-1].get("label") == label and spans[-1].get("line_id") == token["line_id"]:
            span = spans[-1]
            span["text"] += " " + token["text"]
            span["word_ids"].append(token["word_id"])
            span["minimum_field_score"] = min(span["minimum_field_score"], token["confidence"])
            b, t = span["box_normalized"], token["box"]
            span["box_normalized"] = [min(b[0], t[0]), min(b[1], t[1]), max(b[2], t[2]), max(b[3], t[3])]
        else:
            spans.append({"label": label, "line_id": token["line_id"], "text": token["text"],
                          "word_ids": [token["word_id"]], "box_normalized": list(token["box"]),
                          "minimum_field_score": token["confidence"]})
    return [span for span in spans if span["label"] != "O"]


def draw_overlay(image_path, rows, output_path, normalized=False):
    with Image.open(image_path) as opened:
        canvas = opened.convert("RGB")
    draw = ImageDraw.Draw(canvas)
    for index, row in enumerate(rows):
        box = list(row["box"])
        if normalized:
            box = [box[0] * canvas.width / 1000, box[1] * canvas.height / 1000,
                   box[2] * canvas.width / 1000, box[3] * canvas.height / 1000]
        label = row.get("label", "OCR")
        color = "#9CA3AF" if label == "O" else "#007A87"
        draw.rectangle(box, outline=color, width=max(1, canvas.width // 700))
        # IDs link to JSON/CSV; no downloaded fonts or text rendering dependency.
        draw.text((box[0], max(0, box[1] - 12)), f"{index}:{label}", fill=color)
    canvas.save(output_path)


def run_pipeline(input_path, output_dir, model_path=None, *, model_cache_dir=None,
                 page_numbers=None, dpi=300, rotation=0, ocr_config=OCRConfig(),
                 layout_device="auto", ocr_engine=None, field_predictor=None):
    """Run all selected pages; write audit artifacts incrementally, fail visibly on errors.

    engine/predictor injection supports offline integration tests. Normal users
    supply model_path, or omit it for explicit OCR-only inference.
    """
    source, output = Path(input_path), Path(output_dir)
    if not source.is_file():
        raise FileNotFoundError(source)
    output.mkdir(parents=True, exist_ok=False)
    model_meta = None
    summary = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "status": "running",
               "input_path": str(source.resolve()), "input_sha256": sha256_file(source),
               "ocr_config": asdict(ocr_config), "dpi": dpi, "rotation_ccw": rotation,
               "page_numbers": page_numbers, "packages": {}, "pages": [],
               "scope": "OCR and predicted field candidates; no item-price pairing, classification, or ground-truth metrics"}
    for package in ("paddleocr", "paddlex", "paddlepaddle", "PyMuPDF", "torch", "transformers", "numpy"):
        try:
            summary["packages"][package] = version(package)
        except PackageNotFoundError:
            pass
    dump_json(output / "run_manifest.json", summary)
    try:
        if ocr_engine is None:
            ocr_engine = create_paddle_engine(ocr_config)
        if field_predictor is None and model_path is not None:
            field_predictor, model_meta = load_field_predictor(
                model_path, model_cache_dir or output.parent / "model_cache", layout_device)
        summary["mode"] = "ocr_and_fields" if field_predictor is not None else "ocr_only"
        summary["layoutlmv3"] = model_meta
        for page in iter_receipt_images(source, output / "images", page_numbers, dpi, rotation):
            started = time.perf_counter()
            number, image_path = page["page"], page["image_path"]
            summary["current_page"] = number
            page_dir = output / f"page_{number:04d}"
            page_dir.mkdir()
            raw = list(ocr_engine.predict(input=image_path, use_doc_orientation_classify=False,
                                         use_doc_unwarping=False, use_textline_orientation=False,
                                         return_word_box=True))
            if len(raw) != 1:
                raise ValueError(f"Expected one OCR result for page {number}, got {len(raw)}")
            ocr = adapt_paddle_result(raw[0], page["image_size"])
            dump_json(page_dir / "ocr.json", ocr)
            draw_overlay(image_path, ocr["units"], page_dir / "ocr_boxes.png")
            tokens = []
            if field_predictor is not None and ocr["units"]:
                predictions = field_predictor(image_path, ocr["units"])
                for prediction in predictions:
                    unit = ocr["units"][prediction["ocr_region_id"]]
                    tokens.append({**prediction, "line_id": unit["line_id"],
                                   "ocr_score": unit["recognition_score"], "ocr_score_level": "line"})
            status = "no_text" if not ocr["units"] else "ok"
            fields = {"status": status, "mode": summary["mode"], "boxes": "normalized_0_1000",
                      "tokens": tokens, "field_candidates": field_spans(tokens),
                      "scores_are_calibrated": False, "is_ground_truth": False}
            dump_json(page_dir / "fields.json", fields)
            if field_predictor is not None:
                draw_overlay(image_path, tokens, page_dir / "field_boxes.png", normalized=True)
            with (page_dir / "tokens.csv").open("w", newline="", encoding="utf-8-sig") as stream:
                columns = ["word_id", "ocr_region_id", "line_id", "text", "label", "confidence", "ocr_score", "box"]
                writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(tokens)
            summary["pages"].append({**page, "status": status, "ocr_lines": len(ocr["lines"]),
                                     "ocr_words": len(ocr["units"]), "field_tokens": len(tokens),
                                     "elapsed_seconds": time.perf_counter() - started})
            dump_json(output / "run_manifest.json", summary)
            print(f"Page {number}: {len(ocr['units'])} OCR words, {len(tokens)} field tokens ({status})", flush=True)
        summary["status"] = "complete"
    except Exception as error:
        summary["status"] = "failed"
        summary["failed_page"] = summary.get("current_page")
        summary["error"] = f"{type(error).__name__}: {error}"
        dump_json(output / "run_manifest.json", summary)
        raise
    dump_json(output / "run_manifest.json", summary)
    return summary
