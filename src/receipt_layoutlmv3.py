"""Receipt field tagging utilities, embedded in the standalone Colab notebook.

No network calls or model downloads happen on import. Field tagging is not
item/price relation prediction, expense categorization, or end-to-end scoring.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import math
import random
import re
import shutil
import tarfile

import numpy as np
from PIL import Image, ImageOps


LABELS = [
    "O", "MERCHANT", "DATE", "ITEM_NAME", "QUANTITY", "UNIT_PRICE",
    "LINE_AMOUNT", "ITEM_NET_AMOUNT", "ITEM_PRICE_UNSPECIFIED",
    "ITEM_DISCOUNT_UNSPECIFIED", "RECEIPT_DISCOUNT_UNSPECIFIED",
    "SUBTOTAL", "TAX", "TIP", "TOTAL", "SERVICE_CHARGE", "OTHER_CHARGE",
    "SUBITEM_NAME", "SUBITEM_QUANTITY", "SUBITEM_UNIT_PRICE", "SUBITEM_AMOUNT",
]
LABEL2ID = {name: i for i, name in enumerate(LABELS)}
ID2LABEL = dict(enumerate(LABELS))

# None means UNKNOWN/UNSUPERVISED (-100), not a negative O example.
# WildReceipt does not distinguish unit price from extended/final line amount.
WILD_MAP = {
    "Ignore": None, "Others": None,
    "Store_name_value": "MERCHANT", "Store_name_key": "O",
    "Store_addr_value": "O", "Store_addr_key": "O",
    "Tel_value": "O", "Tel_key": "O",
    "Date_value": "DATE", "Date_key": "O",
    "Time_value": "O", "Time_key": "O",
    "Prod_item_value": "ITEM_NAME", "Prod_item_key": "O",
    "Prod_quantity_value": "QUANTITY", "Prod_quantity_key": "O",
    "Prod_price_value": "ITEM_PRICE_UNSPECIFIED", "Prod_price_key": "O",
    "Subtotal_value": "SUBTOTAL", "Subtotal_key": "O",
    "Tax_value": "TAX", "Tax_key": "O",
    "Tips_value": "TIP", "Tips_key": "O",
    "Total_value": "TOTAL", "Total_key": "O",
}
CORD_MAP = {
    "menu.nm": "ITEM_NAME", "menu.cnt": "QUANTITY",
    "menu.unitprice": "UNIT_PRICE", "menu.price": "LINE_AMOUNT",
    "menu.itemsubtotal": "ITEM_NET_AMOUNT",
    # Published wording is insufficient to assume signed discount amounts.
    "menu.discountprice": "ITEM_DISCOUNT_UNSPECIFIED",
    "menu.sub_nm": "SUBITEM_NAME", "menu.sub_cnt": "SUBITEM_QUANTITY",
    "menu.sub_unitprice": "SUBITEM_UNIT_PRICE",
    "menu.sub_price": "SUBITEM_AMOUNT",
    "subtotal.subtotal_price": "SUBTOTAL",
    "subtotal.discount_price": "RECEIPT_DISCOUNT_UNSPECIFIED",
    "subtotal.tax_price": "TAX", "subtotal.service_price": "SERVICE_CHARGE",
    "subtotal.othersvc_price": "OTHER_CHARGE", "total.total_price": "TOTAL",
    "menu.num": "O", "menu.vatyn": "O",
    "total.cashprice": "O", "total.changeprice": "O",
    "total.creditcardprice": "O", "total.emoneyprice": "O",
    "total.menutype_cnt": "O", "total.menuqty_cnt": "O",
    "menu.etc": None, "menu.sub_etc": None, "subtotal.etc": None,
    "total.total_etc": None, "void_menu.nm": None, "void_menu.price": None,
}


def dump_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalize_box(points, width, height):
    """Quadrilateral or xyxy -> clipped, non-inverted 0..1000 xyxy."""
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive")
    if isinstance(points, dict):
        points = [points[f"{axis}{i}"] for i in range(1, 5) for axis in ("x", "y")]
    values = np.asarray(points, dtype=float).reshape(-1)
    if values.size not in (4, 8) or not np.isfinite(values).all():
        raise ValueError(f"Invalid box: {points}")
    xs, ys = values[0::2], values[1::2]
    box = [xs.min() / width, ys.min() / height, xs.max() / width, ys.max() / height]
    return [int(round(float(np.clip(v, 0, 1)) * 1000)) for v in box]


def label_id(name):
    return -100 if name is None else LABEL2ID[name]


def reading_order(regions):
    """Deterministic geometry-only order; no use of target labels or item groups."""
    rows = []
    for region in sorted(regions, key=lambda r: ((r["box"][1] + r["box"][3]) / 2, r["box"][0])):
        box = region["box"]
        center, height = (box[1] + box[3]) / 2, max(1, box[3] - box[1])
        choices = [
            (abs(center - row["center"]), i)
            for i, row in enumerate(rows)
            if abs(center - row["center"]) <= 0.45 * max(height, row["height"])
        ]
        if choices:
            row = rows[min(choices)[1]]
            row["regions"].append(region)
            row["center"] = float(np.mean([(r["box"][1] + r["box"][3]) / 2 for r in row["regions"]]))
            row["height"] = max(row["height"], height)
        else:
            rows.append({"center": center, "height": height, "regions": [region]})
    return [r for row in sorted(rows, key=lambda row: row["center"])
            for r in sorted(row["regions"], key=lambda r: r["box"][0])]


def make_record(receipt_id, source, image_path, regions):
    words, boxes, targets, region_ids = [], [], [], []
    for region in reading_order(regions):
        # Whitespace pieces inherit the ORIGINAL region box. These are not
        # fabricated precise word boxes; the audit records this approximation.
        for piece in re.findall(r"\S+", region["text"]):
            words.append(piece)
            boxes.append(region["box"])
            targets.append(label_id(region["label"]))
            region_ids.append(region["region_id"])
    if not words:
        raise ValueError(f"Empty receipt: {receipt_id}")
    return {"id": receipt_id, "source": source, "image_path": str(image_path),
            "words": words, "boxes": boxes, "labels": targets, "region_ids": region_ids}


def convert_wild(raw, class_names, root):
    relative = Path(raw["file_name"])
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Missing/unsafe WildReceipt image: {relative}")
    with Image.open(path) as image:
        width, height = image.size
    if (width, height) != (raw["width"], raw["height"]):
        raise ValueError(f"Image/annotation size mismatch: {relative}")
    regions = []
    for i, ann in enumerate(raw["annotations"]):
        name = class_names[int(ann["label"])]
        if name not in WILD_MAP:
            raise ValueError(f"Unmapped WildReceipt class: {name}")
        regions.append({"text": ann["text"],
                        "box": normalize_box(ann["box"], width, height),
                        "label": WILD_MAP[name], "region_id": str(i)})
    return make_record("wild:" + relative.as_posix(), "wildreceipt", path, regions)


def convert_cord(ground_truth, image_path, receipt_id):
    gt = json.loads(ground_truth) if isinstance(ground_truth, str) else ground_truth
    if "valid_line" not in gt:
        raise ValueError("CORD must contain valid_line word annotations, not only gt_parse")
    with Image.open(image_path) as image:
        width, height = image.size
    regions = []
    for line_i, line in enumerate(gt["valid_line"]):
        category = line["category"]
        if category not in CORD_MAP:
            raise ValueError(f"Unmapped CORD class {category!r}; inspect before extending CORD_MAP")
        for word_i, word in enumerate(line["words"]):
            key = word.get("is_key", False)
            is_key = key is True or key == 1 or str(key).lower() == "true"
            regions.append({"text": word["text"],
                            "box": normalize_box(word["quad"], width, height),
                            "label": "O" if is_key else CORD_MAP[category],
                            "region_id": f"{line_i}:{word_i}"})
    # Unannotated areas of the image are NOT manufactured as O tokens.
    return make_record(receipt_id, "cord", image_path, regions)


def download_file(url, destination):
    """Cloud-only call. Atomic completed download; no partially cached tar used."""
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    from tqdm.auto import tqdm
    destination = Path(destination)
    if destination.is_file() and destination.stat().st_size > 0:
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(total=3, backoff_factor=1,
                                                              status_forcelist=[429, 500, 502, 503, 504])))
        with session.get(url, stream=True, timeout=(30, 180)) as response:
            response.raise_for_status()
            expected = int(response.headers.get("content-length", 0))
            with temporary.open("wb") as output, tqdm(total=expected or None, unit="B", unit_scale=True,
                                                      desc=destination.name) as progress:
                for block in response.iter_content(1024 * 1024):
                    if block:
                        output.write(block)
                        progress.update(len(block))
            if expected and temporary.stat().st_size != expected:
                raise IOError("Incomplete dataset download; rerun this cell")
    temporary.replace(destination)
    return destination


def safe_extract_tar(archive, destination):
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:*") as tar:
        members = tar.getmembers()
        for member in members:
            target = (destination / member.name).resolve()
            if not target.is_relative_to(destination) or not (member.isdir() or member.isfile()):
                raise ValueError(f"Unsafe archive entry: {member.name}")
        for member in members:
            target = destination / member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)


def load_public_data(data_dir, seed=42, use_wild=True, use_cord=True, cord_revision=None):
    """Read only public TRAIN and validation; no public test split is evaluated."""
    from tqdm.auto import tqdm
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    training, validation, provenance = [], [], {}
    if use_wild:
        url = "https://download.openmmlab.com/mmocr/data/wildreceipt.tar"
        archive = download_file(url, data_dir / "wildreceipt.tar")
        root = data_dir / "wildreceipt"
        marker = data_dir / "wildreceipt_extraction_complete.json"
        if not marker.is_file():
            safe_extract_tar(archive, data_dir)
            if not (root / "train.txt").is_file():
                raise FileNotFoundError("Expected wildreceipt/train.txt after extraction")
            dump_json(marker, {"archive_sha256": file_sha256(archive)})
        classes = {}
        for line in (root / "class_list.txt").read_text(encoding="utf-8").splitlines():
            if line.strip():
                i, name = line.split(maxsplit=1)
                classes[int(i)] = name.strip()
        with (root / "train.txt").open(encoding="utf-8") as stream:
            raw_records = [json.loads(line) for line in stream if line.strip()]
        records = [convert_wild(raw, classes, root) for raw in tqdm(raw_records, desc="WildReceipt annotations")]
        records.sort(key=lambda r: r["id"])
        random.Random(seed).shuffle(records)
        n_val = max(1, round(0.1 * len(records)))
        validation.extend(records[:n_val])
        training.extend(records[n_val:])
        provenance["wildreceipt"] = {"url": url, "archive_sha256": file_sha256(archive),
                                     "read_split": "train.txt only; deterministic 90/10 receipt split",
                                     "class_names": classes,
                                     "note": "archive contains test.txt, but this notebook never reads it"}
    if use_cord:
        from datasets import load_dataset
        from huggingface_hub import HfApi, hf_hub_download
        repo = "naver-clova-ix/cord-v2"
        api = HfApi()
        revision = api.dataset_info(repo, revision=cord_revision).sha
        files = api.list_repo_files(repo, repo_type="dataset", revision=revision)
        data_files = {}
        for split in ("train", "validation"):
            matches = sorted(f for f in files if re.search(rf"(?:^|/){split}-.*\.parquet$", f))
            if not matches:
                raise FileNotFoundError(f"No {split} parquet files at {repo}@{revision}")
            data_files[split] = [hf_hub_download(repo, filename=f, repo_type="dataset", revision=revision)
                                 for f in matches]
        # Explicit files: do not download or load CORD's test parquet.
        corpus = load_dataset("parquet", data_files=data_files)
        image_dir = data_dir / "cord_images" / revision
        image_dir.mkdir(parents=True, exist_ok=True)
        for split, destination in (("train", training), ("validation", validation)):
            for i, example in enumerate(tqdm(corpus[split], desc=f"CORD {split}")):
                path = image_dir / f"{split}_{i:04d}.png"
                if not path.is_file():
                    example["image"].convert("RGB").save(path)
                destination.append(convert_cord(example["ground_truth"], path, f"cord:{split}:{i:04d}"))
        provenance["cord"] = {"repo": repo, "revision": revision,
                               "splits": ["train", "validation"], "license": "CC-BY-4.0"}
    if not training or not validation:
        raise ValueError("At least one dataset must be enabled")
    return training, validation, provenance


def unique_receipts(training, validation):
    """Remove exact decoded-image duplicates; validation takes precedence."""
    from tqdm.auto import tqdm
    seen, removed = {}, []
    result = {"train": [], "validation": []}
    for split, records in (("validation", validation), ("train", training)):
        for record in tqdm(records, desc=f"Image duplicate audit: {split}"):
            with Image.open(record["image_path"]) as image:
                rgb = image.convert("RGB")
                digest = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
            if digest in seen:
                removed.append({"id": record["id"], "split": split, "same_as": seen[digest]})
            else:
                seen[digest] = record["id"]
                record = dict(record, image_sha256=digest)
                result[split].append(record)
    return result["train"], result["validation"], removed


def make_windows(record, tokenizer, max_length=512, stride=128):
    """Split ALL subtokens; supervise one first-subtoken per source word once.

    Overlap ownership uses maximum available context and stable global word IDs.
    Even if a long word crosses a boundary, its continuation is never relabeled
    as a new word. Repeated identical purchases retain different global IDs.
    """
    capacity = max_length - tokenizer.num_special_tokens_to_add(pair=False)
    if not (0 <= stride < capacity):
        raise ValueError("stride must be nonnegative and less than text window capacity")
    if not (len(record["words"]) == len(record["boxes"]) == len(record["labels"])):
        raise ValueError("words/boxes/labels lengths differ")
    encoded = tokenizer(record["words"], boxes=record["boxes"], add_special_tokens=False,
                        truncation=False, return_attention_mask=False)
    tokens, word_ids = encoded["input_ids"], encoded.word_ids()
    first_positions = {}
    for position, word_id in enumerate(word_ids):
        if word_id is not None:
            first_positions.setdefault(word_id, position)
    if set(first_positions) != set(range(len(record["words"]))):
        raise ValueError(f"Tokenizer lost words for {record['id']}")
    spans, start = [], 0
    while start < len(tokens):
        end = min(start + capacity, len(tokens))
        spans.append((start, end))
        if end == len(tokens):
            break
        start = end - stride
    owners = {}
    for word_id, position in first_positions.items():
        candidates = [(min(position - start, end - 1 - position), -window_i)
                      for window_i, (start, end) in enumerate(spans) if start <= position < end]
        owners[word_id] = -max(candidates)[1]
    windows = []
    for window_i, (start, end) in enumerate(spans):
        ids = tokenizer.build_inputs_with_special_tokens(tokens[start:end])
        if len(ids) != end - start + 2:
            raise ValueError("This window builder requires LayoutLMv3's two special tokens")
        padding = max_length - len(ids)
        attention = [1] * len(ids) + [0] * padding
        ids += [tokenizer.pad_token_id] * padding
        boxes = [[0, 0, 0, 0]] + [record["boxes"][word_ids[p]] for p in range(start, end)]
        boxes += [[0, 0, 0, 0]] * (1 + padding)
        labels, owned = [-100] * max_length, [-1] * max_length
        for word_id, position in first_positions.items():
            if owners[word_id] == window_i:
                local = position - start + 1
                labels[local] = record["labels"][word_id]
                owned[local] = word_id
        windows.append({"input_ids": ids, "attention_mask": attention, "bbox": boxes,
                        "labels": labels, "owned_word_ids": owned})
    recovered = [w for win in windows for w in win["owned_word_ids"] if w >= 0]
    assert sorted(recovered) == list(range(len(record["words"])))
    return windows


class ReceiptWindows:
    """Torch-compatible dataset; images resized lazily to avoid RAM blowups."""
    def __init__(self, records, processor, max_length=512, stride=128, training=False):
        from tqdm.auto import tqdm
        self.records, self.processor, self.windows = records, processor, []
        self.dropped_unlabeled_windows = 0
        for record_i, record in enumerate(tqdm(records, desc="Tokenize receipts")):
            for window in make_windows(record, processor.tokenizer, max_length, stride):
                if training and all(label == -100 for label in window["labels"]):
                    self.dropped_unlabeled_windows += 1
                    continue
                self.windows.append(dict(window, record_i=record_i))
        if not self.windows:
            raise ValueError("No usable windows")

    def __len__(self):
        return len(self.windows)

    @lru_cache(maxsize=16)
    def pixels(self, record_i):
        with Image.open(self.records[record_i]["image_path"]) as image:
            # Do not EXIF-transpose annotated data: coordinates refer to raw pixels.
            return self.processor.image_processor(image.convert("RGB"), return_tensors="pt")["pixel_values"][0]

    def __getitem__(self, i):
        import torch
        window = self.windows[i]
        return {**{key: torch.tensor(window[key], dtype=torch.long)
                    for key in ("input_ids", "attention_mask", "bbox", "labels")},
                "pixel_values": self.pixels(window["record_i"])}


def tagging_metrics(predictions, targets):
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    predictions, targets = np.asarray(predictions), np.asarray(targets)
    if predictions.ndim == targets.ndim + 1:
        predictions = predictions.argmax(axis=-1)
    keep = targets != -100
    truth, pred = targets[keep], predictions[keep]
    if not len(truth):
        raise ValueError("No supervised validation words")
    fields = list(range(1, len(LABELS)))
    p, r, f, _ = precision_recall_fscore_support(truth, pred, labels=fields, average="micro", zero_division=0)
    _, _, macro, _ = precision_recall_fscore_support(truth, pred, labels=fields, average="macro", zero_division=0)
    return {"word_accuracy": float(accuracy_score(truth, pred)), "field_micro_precision": float(p),
            "field_micro_recall": float(r), "field_micro_f1": float(f),
            "field_macro_f1_fixed_schema": float(macro), "supervised_words": int(len(truth))}


def merge_window_predictions(dataset, predictions):
    predictions = np.asarray(predictions)
    if predictions.ndim == 3:
        predictions = predictions.argmax(-1)
    if len(predictions) != len(dataset.windows):
        raise ValueError("Prediction/window count mismatch")
    output = [[None] * len(record["words"]) for record in dataset.records]
    for window, pred in zip(dataset.windows, predictions):
        row = output[window["record_i"]]
        for position, word_id in enumerate(window["owned_word_ids"]):
            if word_id >= 0:
                if row[word_id] is not None:
                    raise AssertionError("Duplicate word ownership")
                row[word_id] = int(pred[position])
    if any(value is None for row in output for value in row):
        raise AssertionError("Missing words after merging; use the non-training dataset")
    return output


def predict_ocr_words(model, processor, image, words, boxes, box_space="pixels", max_length=512, stride=128):
    """Field predictions only. Supply external OCR from the SAME image orientation.

    Input boxes are xyxy or quadrilaterals in pixels, or normalized xyxy.
    Result order equals input OCR order; global indices preserve duplicates.
    Does not run OCR, pair prices with items, normalize money, or categorize.
    """
    import torch
    if isinstance(image, (str, Path)):
        with Image.open(image) as opened:
            image = opened.convert("RGB")
    else:
        image = image.convert("RGB")
    if len(words) != len(boxes) or not words:
        raise ValueError("Supply nonempty, equally sized OCR words and boxes")
    if any(not word.strip() for word in words):
        raise ValueError("Filter blank OCR regions and their boxes before inference")
    if box_space not in ("pixels", "normalized"):
        raise ValueError("box_space must be pixels or normalized")
    normalized = [normalize_box(box, *image.size) if box_space == "pixels"
                  else normalize_box(box, 1000, 1000) for box in boxes]
    ordered = reading_order([{"text": word, "box": box, "input_id": i}
                             for i, (word, box) in enumerate(zip(words, normalized))])
    # Use the same whitespace splitting / inherited region geometry as training.
    units, unit_boxes, parents = [], [], []
    for region in ordered:
        for word in re.findall(r"\S+", region["text"]):
            units.append(word)
            unit_boxes.append(region["box"])
            parents.append(region["input_id"])
    record = {"id": "inference", "words": units, "boxes": unit_boxes, "labels": [-100] * len(units)}
    windows = make_windows(record, processor.tokenizer, max_length, stride)
    device = next(model.parameters()).device
    pixels = processor.image_processor(image, return_tensors="pt")["pixel_values"].to(device)
    output = [None] * len(units)
    model.eval()
    with torch.inference_mode():
        for window in windows:
            batch = {key: torch.tensor([window[key]], dtype=torch.long, device=device)
                     for key in ("input_ids", "attention_mask", "bbox")}
            logits = model(**batch, pixel_values=pixels).logits[0].float().softmax(-1).cpu()
            for position, word_id in enumerate(window["owned_word_ids"]):
                if word_id >= 0:
                    score, label = logits[position].max(-1)
                    output[word_id] = {"word_id": word_id, "ocr_region_id": parents[word_id],
                                       "text": units[word_id], "box": unit_boxes[word_id],
                                       "label": model.config.id2label[int(label)],
                                       "confidence": float(score)}
    return sorted(output, key=lambda item: (item["ocr_region_id"], item["word_id"]))
