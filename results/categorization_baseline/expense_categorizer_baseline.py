"""Stage 2 receipt item categorization baselines and public data utilities.

No network calls or heavy ML imports happen on module import. Implements the
project's 12-category receipt item schema (C01-C12), flexible label canonicalization,
public product dataset mappers, receipt-style short-form augmentation, Lookup
baseline, Character n-gram TF-IDF + Logistic Regression baseline, confidence-
threshold evaluation, and a simple Stage-1 -> Stage-2 item grouping helper.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import pickle
import random
import re
from typing import Iterable


CATEGORY_SPECS: tuple[tuple[str, str], ...] = (
    ("C01", "新鲜水果"),
    ("C02", "新鲜蔬菜"),
    ("C03", "冷冻蔬菜"),
    ("C04", "零售肉禽水产及加工肉"),
    ("C05", "乳制品、鸡蛋与豆腐"),
    ("C06", "粮谷、烘焙与甜食"),
    ("C07", "面条与速食主餐"),
    ("C08", "果汁与饮用水"),
    ("C09", "调味品、涂抹酱与食用油"),
    ("C10", "现制肉禽水产菜肴"),
    ("C11", "现制主食、汤菜与套餐"),
    ("C12", "非食品生活用品"),
)
CATEGORIES = [code for code, _ in CATEGORY_SPECS]
CATEGORY_NAMES = dict(CATEGORY_SPECS)
CATEGORY2ID = {code: i for i, code in enumerate(CATEGORIES)}
ID2CATEGORY = dict(enumerate(CATEGORIES))

# Map common aliases (code, Chinese name, combined "C01 新鲜水果", etc.) -> C01..C12.
_NAME_TO_CODE = {name: code for code, name in CATEGORY_SPECS}

DEFAULT_BRAND_CODES = (
    ("Walmart", "GV"),
    ("Walmart", "GREAT VALUE"),
    ("Costco", "KS"),
    ("Costco", "KIRKLAND"),
    ("Target", "GOOD & GATHER"),
    ("Target", "UP&UP"),
    ("Aldi", "SIMPLY NATURE"),
    ("Trader Joe's", "TJ"),
)
SIZE_SUFFIXES = ("12OZ", "16OZ", "1GAL", "2PK", "6CT", "24OZ", "500ML", "1LB")


def normalize_text(text: str | None) -> str:
    """Collapse whitespace and strip surrounding spaces; ignore None and NaN."""
    if text is None or (isinstance(text, float) and math.isnan(text)):
        return ""
    clean = re.sub(r"\s+", " ", str(text)).strip()
    return "" if clean.lower() == "nan" and isinstance(text, float) else clean


def normalize_key(text: str | None) -> str:
    """Case-insensitive canonical lookup key for item/store exact matching."""
    return normalize_text(text).lower()


def canonical_category_label(raw: str | None) -> str | None:
    """Normalize 'C01', 'c1', '新鲜水果', or 'C01 新鲜水果' -> 'C01'..'C12'."""
    text = normalize_text(raw)
    if not text:
        return None
    upper = text.upper()
    if upper in CATEGORY2ID:
        return upper
    m = re.match(r"^C0?(\d{1,2})(?:[\s:：\-_]|$)", upper)
    if m:
        candidate = f"C{int(m.group(1)):02d}"
        if candidate in CATEGORY2ID:
            return candidate
    if text in _NAME_TO_CODE:
        return _NAME_TO_CODE[text]
    for name, code in _NAME_TO_CODE.items():
        if name in text:
            return code
    return None


def category_display(code: str) -> str:
    """Return 'C01 新鲜水果' style display name."""
    name = CATEGORY_NAMES.get(code)
    return f"{code} {name}" if name else code


def format_classifier_input(
    item_text: str,
    store_name: str = "",
    section_header: str = "",
    include_store: bool = True,
    include_section: bool = True,
) -> str:
    """Format classifier text as 'Store | Section | Item'."""
    parts = []
    if include_store and normalize_text(store_name):
        parts.append(normalize_text(store_name))
    if include_section and normalize_text(section_header):
        parts.append(normalize_text(section_header))
    item_clean = normalize_text(item_text)
    if not item_clean:
        raise ValueError("item_text must be nonempty")
    parts.append(item_clean)
    return " | ".join(parts)


def _abbreviate_word(word: str, rng: random.Random) -> str:
    upper = re.sub(r"[^A-Z0-9]", "", word.upper())
    if len(upper) <= 3:
        return upper
    mode = rng.random()
    if mode < 0.45:
        stripped = upper[0] + re.sub(r"[AEIOU]", "", upper[1:])
        return stripped[:6] if len(stripped) >= 2 else upper[:4]
    if mode < 0.8:
        cut = rng.randint(3, min(6, len(upper)))
        return upper[:cut]
    return upper


def synthesize_receipt_short_form(
    product_name: str,
    store_name: str = "",
    rng: random.Random | None = None,
) -> tuple[str, str]:
    """Turn a full product name into a synthetic receipt-style short code."""
    rng = rng or random.Random(42)
    clean = normalize_text(product_name)
    tokens = [t for t in re.split(r"[\s\-_/]+", clean) if t]
    if not tokens:
        return clean.upper(), normalize_text(store_name)

    chosen_store = normalize_text(store_name)
    prefix = ""
    if not chosen_store and rng.random() < 0.6:
        chosen_store, brand_code = rng.choice(DEFAULT_BRAND_CODES)
        if rng.random() < 0.65:
            prefix = brand_code

    max_keep = min(4, len(tokens))
    kept = tokens[: rng.randint(min(2, max_keep), max_keep)]
    abbreviated = [w for w in (_abbreviate_word(t, rng) for t in kept) if w]
    if prefix:
        abbreviated.insert(0, prefix)
    if rng.random() < 0.5:
        abbreviated.append(rng.choice(SIZE_SUFFIXES))
    return " ".join(abbreviated) or clean.upper(), chosen_store


def _combine_tags(categories_text: str | None, extra: Iterable[str] | None) -> str:
    parts = [str(categories_text or "")]
    if extra:
        parts.extend(str(item) for item in extra if item)
    return " ".join(parts).lower()


# Ordered from most specific to broadest to map retail product taxonomies to C01-C09, C12.
# C10 (现制肉禽水产菜肴) and C11 (现制主食、汤菜与套餐) are prepared/restaurant dishes
# and should primarily come from annotated receipt/menu data rather than retail barcodes.
_FOOD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("C03", (
        "frozen vegetable", "frozen vegetables", "frozen peas", "frozen corn",
        "frozen spinach", "frozen broccoli", "frozen edamame", "frozen mixed vegetables",
    )),
    ("C08", (
        "fruit juice", "fruit juices", "vegetable juice", "orange juice", "apple juice",
        "drinking water", "mineral water", "spring water", "sparkling water",
        "bottled water", "waters", "juices and nectars", "smoothie",
    )),
    ("C09", (
        "condiment", "condiments", "sauce", "sauces", "dressing", "seasoning", "spice",
        "spices", "ketchup", "mustard", "mayonnaise", "vinegar", "cooking oil", "olive oil",
        "vegetable oil", "sesame oil", "spread", "spreads", "jam", "jams", "peanut butter",
        "honey", "syrup", "salsa", "soy sauce", "dip",
    )),
    ("C07", (
        "noodle", "noodles", "ramen", "instant noodle", "pasta", "spaghetti", "macaroni",
        "frozen meal", "frozen meals", "ready meal", "microwave meal", "instant meal",
        "dumpling", "dumplings", "pizza", "lasagna", "burrito",
    )),
    ("C05", (
        "dairy", "milk", "cheese", "yogurt", "yoghurt", "butter", "cream", "egg", "eggs",
        "tofu", "soy milk", "curd", "kefir",
    )),
    ("C04", (
        "meat", "meats", "poultry", "chicken", "beef", "pork", "lamb", "turkey", "duck",
        "seafood", "fish", "salmon", "shrimp", "tuna", "sausage", "bacon", "ham", "salami",
        "deli meat", "processed meat", "hot dog",
    )),
    ("C01", (
        "fresh fruit", "fresh fruits", "fruits", "apple", "apples", "banana", "bananas",
        "orange", "oranges", "berry", "berries", "strawberry", "blueberry", "grape", "grapes",
        "mango", "peach", "pear", "melon", "watermelon", "pineapple", "avocado", "citrus",
    )),
    ("C02", (
        "fresh vegetable", "fresh vegetables", "vegetables", "salad", "lettuce", "spinach",
        "tomato", "tomatoes", "onion", "onions", "potato", "potatoes", "carrot", "carrots",
        "broccoli", "cucumber", "pepper", "cabbage", "mushroom", "mushrooms", "garlic",
    )),
    ("C06", (
        "grain", "grains", "rice", "oat", "oats", "oatmeal", "flour", "cereal", "cereals",
        "bread", "breads", "bakery", "bagel", "croissant", "muffin", "cake", "cakes",
        "pastry", "pastries", "cookie", "cookies", "biscuit", "biscuits", "cracker",
        "chocolate", "candy", "candies", "sweet", "sweets", "dessert", "desserts",
    )),
)


def _match_rules(blob: str, rules: tuple[tuple[str, tuple[str, ...]], ...]) -> str | None:
    if not blob.strip():
        return None
    for target, keywords in rules:
        if any(kw in blob for kw in keywords):
            return target
    return None


def map_openfoodfacts_category(
    categories_text: str | None,
    categories_tags: Iterable[str] | None = None,
    product_name: str | None = None,
) -> str | None:
    """Map Open Food Facts food entry to C01-C09, or None if unmapped."""
    extra = list(categories_tags or [])
    if product_name:
        extra.append(product_name)
    return _match_rules(_combine_tags(categories_text, extra), _FOOD_RULES)


def map_nonfood_category(
    categories_text: str | None = None,
    title: str | None = None,
) -> str | None:
    """Map non-food household / personal-care / daily supply items to C12."""
    blob = _combine_tags(categories_text, [title] if title else None)
    if not blob.strip():
        return None
    return "C12"


def extract_wildreceipt_items(train_txt_path: str | Path, class_list_path: str | Path) -> list[dict]:
    """Extract (store_name, item_text) pairs from WildReceipt train.txt for C01-C12 labeling."""
    classes = {}
    for line in Path(class_list_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            idx, name = line.split(maxsplit=1)
            classes[int(idx)] = name.strip()

    rows = []
    with Path(train_txt_path).open(encoding="utf-8") as stream:
        for line_no, raw_line in enumerate(stream):
            if not raw_line.strip():
                continue
            rec = json.loads(raw_line)
            stores = []
            items = []
            for ann in rec.get("annotations", []):
                cls_name = classes.get(int(ann["label"]), "")
                text = normalize_text(ann.get("text"))
                if not text:
                    continue
                if cls_name == "Store_name_value":
                    stores.append(text)
                elif cls_name == "Prod_item_value":
                    items.append(text)
            store_name = " ".join(stores)
            for item_idx, item_text in enumerate(items):
                rows.append({
                    "group_id": f"wild:{rec['file_name']}",
                    "source": "wildreceipt",
                    "store_name": store_name,
                    "section_header": "",
                    "item_text": item_text,
                    "item_index": item_idx,
                    "label": "",
                    "line_no": line_no,
                })
    return rows


def split_records_by_group(
    records: list[dict],
    val_ratio: float = 0.2,
    seed: int = 42,
    group_key: str = "group_id",
) -> tuple[list[dict], list[dict]]:
    """Deterministic group split so original & synthetic short forms never leak across splits."""
    if not (0.0 < val_ratio < 1.0):
        raise ValueError("val_ratio must be in (0, 1)")
    grouped: dict[str, list[dict]] = defaultdict(list)
    for i, rec in enumerate(records):
        gid = str(rec.get(group_key) or f"row:{i}")
        grouped[gid].append(rec)

    keys = sorted(grouped)
    random.Random(seed).shuffle(keys)
    n_val_groups = max(1, round(len(keys) * val_ratio)) if len(keys) > 1 else 0
    val_keys = set(keys[:n_val_groups])

    train_split, val_split = [], []
    for key in keys:
        target = val_split if key in val_keys else train_split
        target.extend(grouped[key])
    return train_split, val_split


def _require_canonical_label(raw_label: str) -> str:
    label = canonical_category_label(raw_label)
    if label is None or label not in CATEGORY2ID:
        raise ValueError(f"Unknown category label: {raw_label!r}")
    return label


class LookupBaseline:
    """Exact-match lookup baseline (store + item, with optional item-only fallback)."""

    def __init__(self, use_item_fallback: bool = True, default_label: str = "C12"):
        self.use_item_fallback = use_item_fallback
        self.default_label = _require_canonical_label(default_label)
        self.store_item_table: dict[tuple[str, str], str] = {}
        self.item_table: dict[str, str] = {}
        self.majority_label: str = self.default_label

    def fit(self, records: Iterable[dict]) -> "LookupBaseline":
        pair_counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
        item_counts: dict[str, Counter] = defaultdict(Counter)
        global_counts: Counter = Counter()

        for rec in records:
            label = _require_canonical_label(rec["label"])
            store_k = normalize_key(rec.get("store_name"))
            item_k = normalize_key(rec["item_text"])
            if not item_k:
                continue
            pair_counts[(store_k, item_k)][label] += 1
            item_counts[item_k][label] += 1
            global_counts[label] += 1

        if not global_counts:
            raise ValueError("Cannot fit LookupBaseline on empty records")

        self.store_item_table = {k: c.most_common(1)[0][0] for k, c in pair_counts.items()}
        self.item_table = {k: c.most_common(1)[0][0] for k, c in item_counts.items()}
        self.majority_label = global_counts.most_common(1)[0][0]
        return self

    def predict_one(self, item_text: str, store_name: str = "") -> tuple[str, float, str]:
        store_k = normalize_key(store_name)
        item_k = normalize_key(item_text)
        if (store_k, item_k) in self.store_item_table:
            return self.store_item_table[(store_k, item_k)], 1.0, "store_item_exact"
        if self.use_item_fallback and item_k in self.item_table:
            return self.item_table[item_k], 0.8, "item_only_exact"
        return self.majority_label, 0.0, "majority_fallback"

    def predict_with_details(self, records: Iterable[dict]) -> list[dict]:
        outputs = []
        for rec in records:
            label, conf, match_type = self.predict_one(rec["item_text"], rec.get("store_name", ""))
            outputs.append({
                "label": label,
                "label_name": CATEGORY_NAMES[label],
                "confidence": conf,
                "match_type": match_type,
            })
        return outputs

    def predict(self, records: Iterable[dict]) -> list[str]:
        return [row["label"] for row in self.predict_with_details(records)]

    def to_dict(self) -> dict:
        return {
            "use_item_fallback": self.use_item_fallback,
            "default_label": self.default_label,
            "majority_label": self.majority_label,
            "store_item_table": {f"{s}\t{i}": lbl for (s, i), lbl in self.store_item_table.items()},
            "item_table": self.item_table,
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "LookupBaseline":
        obj = cls(
            use_item_fallback=payload["use_item_fallback"],
            default_label=payload["default_label"],
        )
        obj.majority_label = payload["majority_label"]
        obj.store_item_table = {
            tuple(k.split("\t", 1)): v for k, v in payload["store_item_table"].items()
        }
        obj.item_table = dict(payload["item_table"])
        return obj


class TfidfLogRegBaseline:
    """Character n-gram TF-IDF + Logistic Regression baseline."""

    def __init__(
        self,
        ngram_range: tuple[int, int] = (3, 5),
        min_df: int = 2,
        c_value: float = 2.0,
        max_iter: int = 1000,
        include_store: bool = True,
        include_section: bool = True,
        random_state: int = 42,
    ):
        self.ngram_range = ngram_range
        self.min_df = min_df
        self.c_value = c_value
        self.max_iter = max_iter
        self.include_store = include_store
        self.include_section = include_section
        self.random_state = random_state
        self.pipeline = None

    def _format_records(self, records: Iterable[dict]) -> list[str]:
        return [
            format_classifier_input(
                rec["item_text"],
                store_name=rec.get("store_name", ""),
                section_header=rec.get("section_header", ""),
                include_store=self.include_store,
                include_section=self.include_section,
            )
            for rec in records
        ]

    def fit(self, records: list[dict]) -> "TfidfLogRegBaseline":
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline

        texts = self._format_records(records)
        labels = [_require_canonical_label(rec["label"]) for rec in records]

        self.pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=self.ngram_range,
                lowercase=True,
                min_df=self.min_df,
                sublinear_tf=True,
            )),
            ("lr", LogisticRegression(
                C=self.c_value,
                max_iter=self.max_iter,
                class_weight="balanced",
                random_state=self.random_state,
            )),
        ])
        self.pipeline.fit(texts, labels)
        return self

    def predict(self, records: list[dict]) -> list[str]:
        if self.pipeline is None:
            raise RuntimeError("Model must be fit before calling predict")
        return self.pipeline.predict(self._format_records(records)).tolist()

    def predict_with_confidence(self, records: list[dict]) -> list[dict]:
        if self.pipeline is None:
            raise RuntimeError("Model must be fit before calling predict_with_confidence")
        probs = self.pipeline.predict_proba(self._format_records(records))
        classes = self.pipeline.classes_
        results = []
        for row in probs:
            best_idx = int(row.argmax())
            code = str(classes[best_idx])
            results.append({
                "label": code,
                "label_name": CATEGORY_NAMES.get(code, code),
                "confidence": float(row[best_idx]),
            })
        return results

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as stream:
            pickle.dump(self, stream)
        return path

    @classmethod
    def load(cls, path: str | Path) -> "TfidfLogRegBaseline":
        with Path(path).open("rb") as stream:
            return pickle.load(stream)


def classification_metrics(
    y_true: list[str],
    y_pred: list[str],
    categories: list[str] = CATEGORIES,
) -> dict:
    """Compute overall accuracy, macro-F1, weighted-F1, and per-category metrics."""
    from sklearn.metrics import accuracy_score, classification_report, f1_score

    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("y_true and y_pred must be nonempty and equal length")

    y_true_c = [_require_canonical_label(y) for y in y_true]
    y_pred_c = [_require_canonical_label(y) for y in y_pred]
    present = sorted(set(y_true_c) | set(y_pred_c), key=lambda c: CATEGORY2ID.get(c, 999))
    macro_present = float(f1_score(y_true_c, y_pred_c, labels=present, average="macro", zero_division=0))
    macro_fixed = float(f1_score(y_true_c, y_pred_c, labels=categories, average="macro", zero_division=0))
    report = classification_report(
        y_true_c, y_pred_c, labels=categories, output_dict=True, zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(y_true_c, y_pred_c)),
        "macro_f1_present_classes": macro_present,
        "macro_f1_fixed_12_classes": macro_fixed,
        "weighted_f1": float(f1_score(y_true_c, y_pred_c, labels=present, average="weighted", zero_division=0)),
        "support": len(y_true_c),
        "present_classes": present,
        "per_class": {cat: report[cat] for cat in categories},
    }


def confidence_threshold_report(
    y_true: list[str],
    y_pred: list[str],
    confidences: list[float],
    thresholds: Iterable[float] = (0.0, 0.5, 0.6, 0.7, 0.8, 0.9),
) -> list[dict]:
    """Evaluate accuracy vs auto-accepted coverage across confidence thresholds."""
    if not (len(y_true) == len(y_pred) == len(confidences)):
        raise ValueError("y_true, y_pred, and confidences must have identical lengths")
    y_true_c = [_require_canonical_label(y) for y in y_true]
    y_pred_c = [_require_canonical_label(y) for y in y_pred]
    total = len(y_true_c)
    rows = []
    for threshold in thresholds:
        accepted = [
            (yt == yp)
            for yt, yp, conf in zip(y_true_c, y_pred_c, confidences)
            if conf >= threshold
        ]
        n_acc = len(accepted)
        rows.append({
            "threshold": float(threshold),
            "accepted_count": n_acc,
            "total_count": total,
            "accepted_share": (n_acc / total) if total else 0.0,
            "accepted_accuracy": (sum(accepted) / n_acc) if n_acc else None,
        })
    return rows


def group_stage1_items_heuristic(
    stage1_tokens: list[dict],
    y_tolerance: int = 35,
) -> dict:
    """Group Stage-1 word predictions into merchant + item lines by vertical geometry."""
    merchants = [t["text"] for t in stage1_tokens if t.get("label") == "MERCHANT"]
    store_name = normalize_text(" ".join(merchants))

    item_lines: list[dict] = []
    for tok in stage1_tokens:
        if tok.get("label") != "ITEM_NAME":
            continue
        box = tok["box"]
        y_mid = (box[1] + box[3]) / 2.0
        if item_lines and abs(y_mid - item_lines[-1]["y_mid"]) <= y_tolerance:
            item_lines[-1]["tokens"].append(tok["text"])
            item_lines[-1]["y_mid"] = (item_lines[-1]["y_mid"] + y_mid) / 2.0
            item_lines[-1]["x_max"] = max(item_lines[-1]["x_max"], box[2])
        else:
            item_lines.append({
                "tokens": [tok["text"]],
                "y_mid": y_mid,
                "x_max": box[2],
                "price": None,
            })

    price_labels = {"LINE_AMOUNT", "ITEM_NET_AMOUNT", "ITEM_PRICE_UNSPECIFIED"}
    price_tokens = [t for t in stage1_tokens if t.get("label") in price_labels]
    used_prices = set()
    for line in item_lines:
        best_idx, best_dist = None, None
        for idx, ptok in enumerate(price_tokens):
            if idx in used_prices:
                continue
            p_box = ptok["box"]
            p_ymid = (p_box[1] + p_box[3]) / 2.0
            dy = abs(p_ymid - line["y_mid"])
            if dy <= y_tolerance and (best_dist is None or dy < best_dist):
                best_idx, best_dist = idx, dy
        if best_idx is not None:
            used_prices.add(best_idx)
            line["price"] = price_tokens[best_idx]["text"]

    return {
        "store_name": store_name,
        "items": [
            {
                "item_text": normalize_text(" ".join(line["tokens"])),
                "line_price": line["price"],
            }
            for line in item_lines
            if line["tokens"]
        ],
    }


def categorize_receipt_items(
    stage1_tokens: list[dict],
    classifier: TfidfLogRegBaseline | LookupBaseline,
    review_threshold: float = 0.7,
) -> dict:
    """Run heuristic grouping + Stage-2 classifier to output C01-C12 receipt JSON."""
    grouped = group_stage1_items_heuristic(stage1_tokens)
    store_name = grouped["store_name"]
    items_out = []
    if grouped["items"]:
        payload = [{"store_name": store_name, "item_text": it["item_text"]} for it in grouped["items"]]
        if isinstance(classifier, LookupBaseline):
            preds = classifier.predict_with_details(payload)
        else:
            preds = classifier.predict_with_confidence(payload)
        for item, pred in zip(grouped["items"], preds):
            items_out.append({
                "item_text": item["item_text"],
                "line_price": item["line_price"],
                "category": pred["label"],
                "category_name": pred["label_name"],
                "confidence": pred["confidence"],
                "needs_review": pred["confidence"] < review_threshold,
            })
    return {
        "store_name": store_name or None,
        "items": items_out,
    }


def stable_id(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def write_csv(path: str | Path, rows: list[dict], fieldnames: list[str] | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path
