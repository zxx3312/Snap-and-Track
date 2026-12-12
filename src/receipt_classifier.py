"""Load the locally trained DistilBERT export without executing archive code."""
import json
from pathlib import Path, PurePosixPath
import shutil
from zipfile import ZipFile

from receipt_ocr import dump_json, sha256_file


def resolve_classifier(source, cache):
    source = Path(source)
    if source.is_dir():
        directory = source
    else:
        if not source.is_file() or source.suffix.lower() != ".zip":
            raise FileNotFoundError("Classifier model not found. Set SNAP_CLASSIFIER_MODEL to a trained directory or ZIP.")
        digest = sha256_file(source)
        directory = Path(cache) / digest[:20]
        marker = directory / "verified_archive.json"
        if marker.is_file():
            data = json.loads(marker.read_text(encoding="utf-8"))
            if data["archive_sha256"] != digest or not all((directory / n).is_file() and sha256_file(directory / n) == h
                                                         for n, h in data["files"].items()):
                raise ValueError("Cached classifier changed; use a fresh SNAP_MODEL_CACHE directory.")
            return directory
        allowed = {"config.json", "model.safetensors", "tokenizer_config.json", "tokenizer.json",
                   "special_tokens_map.json", "vocab.txt", "added_tokens.json"}
        with ZipFile(source) as archive:
            names = archive.namelist()
            roots = [n[:-len("config.json")] for n in names if PurePosixPath(n).name == "config.json"
                     and n[:-len("config.json")] + "model.safetensors" in names]
            if len(names) != len(set(names)) or len(roots) != 1:
                raise ValueError("Classifier ZIP must contain exactly one safetensors model without duplicate files.")
            root = roots[0]
            if not all(root + n in names for n in {"config.json", "model.safetensors", "tokenizer_config.json", "vocab.txt"}):
                raise ValueError("Classifier ZIP is missing model or tokenizer files.")
            directory.mkdir(parents=True, exist_ok=True)
            hashes = {}
            for name in sorted(allowed):
                if root + name in names:
                    with archive.open(root + name) as src, (directory / name).open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                    hashes[name] = sha256_file(directory / name)
            dump_json(marker, {"archive_sha256": digest, "files": hashes})
    if not all((directory / n).is_file() for n in ("config.json", "model.safetensors")):
        raise ValueError("Expected a trained classifier with config.json and model.safetensors.")
    return directory


def classifier_labels(source):
    """Inspect the export without loading weights or importing Torch."""
    source = Path(source)
    if source.is_dir():
        config = json.loads((source / "config.json").read_text(encoding="utf-8"))
    else:
        with ZipFile(source) as archive:
            roots = [n for n in archive.namelist() if PurePosixPath(n).name == "config.json"
                     and n[:-len("config.json")] + "model.safetensors" in archive.namelist()]
            if len(roots) != 1:
                raise ValueError("Expected exactly one classifier export in the ZIP.")
            config = json.loads(archive.read(roots[0]))
    labels = config.get("id2label", {})
    if config.get("model_type") != "distilbert" or set(labels) != {str(i) for i in range(12)}:
        raise ValueError("Expected a trained 12-class DistilBERT export with explicit labels.")
    ordered = [labels[str(i)] for i in range(12)]
    if set(ordered) not in ({f"C{i:02d}" for i in range(1, 13)}, {f"N{i:02d}" for i in range(1, 13)}):
        raise ValueError("Classifier labels must be C01–C12 or N01–N12.")
    return ordered


def model_schema(source, configured="auto"):
    labels = classifier_labels(source)
    detected = "receipt-12-v4" if labels[0].startswith("N") else "receipt-12-v1.1"
    if configured == "auto":
        return detected
    if configured not in {"receipt-12-v4", "receipt-12-v2", "receipt-12-v1.1"}:
        raise ValueError("Unsupported SNAP_CLASSIFIER_SCHEMA.")
    if (configured == "receipt-12-v4") != (detected == "receipt-12-v4"):
        raise ValueError("SNAP_CLASSIFIER_SCHEMA does not match the classifier's label IDs.")
    return configured


def load_classifier(source, cache, device="auto"):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification

    directory = resolve_classifier(source, cache)
    tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(directory, local_files_only=True,
                                                              use_safetensors=True)
    labels = classifier_labels(directory)
    canonical = sorted(labels)
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device).eval()

    @torch.inference_mode()
    def predict(names):
        results = []
        for offset in range(0, len(names), 32):
            batch = tokenizer(names[offset:offset + 32], padding=True, truncation=True,
                              max_length=96, return_token_type_ids=False, return_tensors="pt").to(device)
            probabilities = model(**batch).logits.softmax(-1)
            scores, labels = probabilities.max(-1)
            for row, score, label in zip(probabilities.tolist(), scores.tolist(), labels.tolist()):
                results.append({"category": model.config.id2label[label], "confidence": score,
                                "probabilities": {model.config.id2label[i]: p for i, p in enumerate(row)}})
        return results

    return predict, {"model": directory.name, "weights_sha256": sha256_file(directory / "model.safetensors"),
                     "device": device, "max_length": 96, "labels": canonical}
