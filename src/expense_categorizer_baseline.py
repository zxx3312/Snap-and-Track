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
import unicodedata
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
CATEGORY_NAMES_EN = {
    "C01": "Fresh Fruit",
    "C02": "Fresh Vegetables",
    "C03": "Frozen Vegetables",
    "C04": "Retail Meat, Poultry & Seafood",
    "C05": "Dairy, Eggs & Tofu",
    "C06": "Grains, Bakery & Sweets",
    "C07": "Noodles & Instant Meals",
    "C08": "Juice & Drinking Water",
    "C09": "Condiments, Spreads & Cooking Oils",
    "C10": "Prepared Meat, Poultry & Seafood Dishes",
    "C11": "Prepared Mains, Soups & Combos",
    "C12": "Non-food Household Items",
}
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
    min_keep = min(2, max_keep)
    kept = tokens[: rng.randint(min_keep, max_keep)]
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


# Ordered from most specific to broadest to map product taxonomies to C01-C12.
_FOOD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("C10", (
        "rotisserie chicken", "roasted chicken", "roast chicken", "grilled chicken",
        "fried chicken", "chicken tenders", "chicken wings", "bbq ribs", "barbecue ribs",
        "pulled pork", "roast beef", "beef brisket", "grilled salmon", "baked salmon",
        "baked cod", "fish and chips", "fried shrimp", "shrimp scampi",
        "prepared meat dish", "prepared poultry", "prepared seafood dish",
        "cooked poultry dish", "ready-to-eat chicken", "hot deli chicken",
    )),
    ("C11", (
        "prepared soup", "tomato soup", "chicken soup", "vegetable soup", "beef stew",
        "rice bowl", "fried rice", "rice and beans", "lunch combo", "dinner combo",
        "meal combo", "combo plate", "prepared main dish", "family meal",
        "casserole", "meatloaf dinner", "turkey and gravy",
    )),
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
    """Map public food metadata to C01-C11, or None if unmapped."""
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


def normalize_product_name(text: str | None) -> str:
    """Create a stable, punctuation-insensitive identity key for product names."""
    normalized = unicodedata.normalize("NFKC", normalize_text(text)).casefold()
    return "".join(char for char in normalized if char.isalnum())


def _normalized_product_id(value: object) -> str:
    normalized = unicodedata.normalize("NFKC", normalize_text(str(value))).casefold()
    return "".join(char for char in normalized if char.isalnum())


def _source_family(source: str) -> str:
    if source.startswith("off_"):
        return "open_food_facts"
    if source.startswith("raw_meta_"):
        return "amazon"
    if source == "custom_labeled":
        return "custom"
    if source == "simulated_template":
        return "simulated"
    return source or "unknown"


def _record_product_tokens(record: dict) -> set[str]:
    tokens = set()
    name_key = normalize_product_name(record.get("item_text"))
    if name_key:
        tokens.add(f"name:{name_key}")

    source = normalize_text(record.get("source"))
    barcode = record.get("barcode")
    asin = record.get("asin")
    product_id = record.get("product_id")
    if barcode:
        product_id_key = _normalized_product_id(barcode)
        if product_id_key:
            tokens.add(f"id:barcode:{product_id_key}")
    elif asin:
        product_id_key = _normalized_product_id(asin)
        if product_id_key:
            tokens.add(f"id:asin:{product_id_key}")
    elif not product_id and _source_family(source) in {"open_food_facts", "amazon", "simulated"}:
        group_id = normalize_text(record.get("group_id"))
        if ":" in group_id:
            product_id = group_id.split(":", 1)[1]
    if product_id and not barcode and not asin:
        product_id_key = _normalized_product_id(product_id)
        if product_id_key:
            tokens.add(f"id:{_source_family(source)}:{product_id_key}")
    return tokens


def strip_group_query_prefix(group_id: str | None) -> str:
    """Remove a source/query prefix from a product-level group identifier."""
    value = normalize_text(group_id)
    if ":" in value:
        return value.split(":", 1)[1].strip()
    return value


def deduplicate_records(records: Iterable[dict]) -> tuple[list[dict], dict]:
    """Deduplicate by normalized product name/barcode and build leakage groups.

    Duplicate rows with conflicting labels are dropped rather than arbitrarily
    selecting one label. Original receipt groups remain connected for splitting.
    """
    rows = [dict(record) for record in records]
    if not rows:
        return [], {
            "input_records": 0,
            "deduplicated_records": 0,
            "records_removed_total": 0,
            "conflicting_product_groups_dropped": 0,
        }

    product_parent = list(range(len(rows)))
    split_parent = list(range(len(rows)))

    def find(parent: list[int], index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(parent: list[int], left: int, right: int) -> None:
        root_left = find(parent, left)
        root_right = find(parent, right)
        if root_left != root_right:
            parent[root_right] = root_left

    product_owner: dict[str, int] = {}
    split_owner: dict[str, int] = {}
    for index, record in enumerate(rows):
        tokens = _record_product_tokens(record)
        if not tokens:
            raise ValueError(f"Record {index} has neither product name nor product ID")
        for token in tokens:
            owner = product_owner.setdefault(token, index)
            union(product_parent, index, owner)
            split_owner.setdefault(token, index)

        source = normalize_text(record.get("source"))
        group_id = normalize_text(record.get("group_id"))
        if group_id:
            family = _source_family(source)
            canonical_group = strip_group_query_prefix(group_id)
            split_token = f"group:{family}:{canonical_group}"
            owner = split_owner.setdefault(split_token, index)
            union(split_parent, index, owner)

    product_components: dict[int, list[int]] = defaultdict(list)
    split_component_tokens: dict[int, set[str]] = defaultdict(set)
    for index, record in enumerate(rows):
        product_components[find(product_parent, index)].append(index)
        split_root = find(split_parent, index)
        split_component_tokens[split_root].update(_record_product_tokens(record))
        group_id = normalize_text(record.get("group_id"))
        if group_id:
            split_component_tokens[split_root].add(
                f"group:{_source_family(normalize_text(record.get('source')))}:"
                f"{strip_group_query_prefix(group_id)}"
            )

    kept = []
    conflicts = 0

    def source_priority(index: int) -> int:
        family = _source_family(normalize_text(rows[index].get("source")))
        if rows[index].get("source_type") == "custom" or family == "custom":
            return 0
        if rows[index].get("source_type") == "simulated" or family == "simulated":
            return 2
        return 1

    for indices in product_components.values():
        labels = {_require_canonical_label(rows[index]["label"]) for index in indices}
        if len(labels) != 1:
            conflicts += 1
            continue

        preferred = min(
            indices,
            key=lambda index: (
                source_priority(index),
                -len(normalize_text(rows[index].get("item_text"))),
                normalize_text(rows[index].get("source")),
                normalize_text(rows[index].get("item_text")).casefold(),
            ),
        )
        record = dict(rows[preferred])
        split_root = find(split_parent, preferred)
        component_identity = "|".join(sorted(split_component_tokens[split_root]))
        record["label"] = next(iter(labels))
        record["group_id"] = f"group:{stable_id(component_identity)}"
        record["product_identity"] = stable_id(
            "|".join(sorted(_record_product_tokens(record)))
        )
        kept.append(record)

    kept.sort(key=lambda record: (record["label"], record["group_id"], record["item_text"]))
    return kept, {
        "input_records": len(rows),
        "deduplicated_records": len(kept),
        "records_removed_total": len(rows) - len(kept),
        "conflicting_product_groups_dropped": conflicts,
    }


_C10_TEMPLATE_DISHES = (
    "Rotisserie Chicken", "Grilled Chicken Breast", "Fried Chicken Tenders",
    "BBQ Pork Ribs", "Roast Beef", "Beef Brisket", "Roast Turkey",
    "Grilled Salmon", "Fried Shrimp", "Baked Cod Fillet",
)
_C11_TEMPLATE_DISHES = (
    "Chicken Fried Rice", "Vegetable Fried Rice", "Beef Stew", "Tomato Soup",
    "Chicken Soup", "Rice and Beans", "Teriyaki Rice Bowl", "Meatloaf Dinner",
    "Vegetable Casserole", "Turkey and Gravy",
)
_PREPARED_FOOD_CONTEXTS = (
    "Deli Plate", "Hot Dinner", "Prepared Meal", "with Side", "Family Meal",
    "Dinner Plate", "Ready to Serve", "Market Kitchen", "Lunch Special", "Combo",
)


def make_prepared_food_templates(
    records: Iterable[dict],
    minimum_groups_per_class: int = 100,
) -> list[dict]:
    """Fill C10/C11 deficits with explicitly simulated, deterministic templates."""
    if minimum_groups_per_class < 1:
        raise ValueError("minimum_groups_per_class must be positive")

    rows = list(records)
    group_counts = {
        code: len({
            str(record.get("group_id"))
            for record in rows
            if _require_canonical_label(record["label"]) == code
        })
        for code in ("C10", "C11")
    }
    known_names = {
        normalize_product_name(record.get("item_text"))
        for record in rows
    }
    templates = []
    for code, dishes in (("C10", _C10_TEMPLATE_DISHES), ("C11", _C11_TEMPLATE_DISHES)):
        needed = max(0, minimum_groups_per_class - group_counts[code])
        for dish in dishes:
            for context in _PREPARED_FOOD_CONTEXTS:
                if needed == 0:
                    break
                name = f"{dish} {context}"
                name_key = normalize_product_name(name)
                if name_key in known_names:
                    continue
                known_names.add(name_key)
                product_id = f"sim-{code.lower()}-{stable_id(name_key)}"
                templates.append({
                    "group_id": f"simulated_template:{product_id}",
                    "product_id": product_id,
                    "source": "simulated_template",
                    "source_type": "simulated",
                    "item_text": name,
                    "store_name": "",
                    "section_header": "",
                    "label": code,
                    "is_synthetic": False,
                    "label_origin": "simulated_template",
                })
                needed -= 1
            if needed == 0:
                break
        if needed:
            raise ValueError(
                f"Only {minimum_groups_per_class - needed} unique templates available for {code}; "
                f"need {minimum_groups_per_class} groups"
            )
    return templates


def split_records_stratified_by_group(
    records: list[dict],
    validation_ratio: float = 0.2,
    seed: int = 42,
    minimum_train_groups_per_class: int = 20,
    minimum_validation_groups_per_class: int = 5,
) -> tuple[list[dict], list[dict]]:
    """Choose a deterministic stratified-group holdout with class coverage guards."""
    from sklearn.model_selection import StratifiedGroupKFold

    if not records:
        raise ValueError("Cannot split an empty dataset")
    if not 0.0 < validation_ratio < 1.0:
        raise ValueError("validation_ratio must be in (0, 1)")
    n_splits = round(1 / validation_ratio)
    if n_splits < 2 or abs((1 / n_splits) - validation_ratio) > 1e-8:
        raise ValueError("validation_ratio must be the reciprocal of an integer (e.g. 0.2)")

    labels = [_require_canonical_label(record["label"]) for record in records]
    groups = [str(record.get("group_id") or f"row:{index}") for index, record in enumerate(records)]
    group_counts: dict[str, set[str]] = defaultdict(set)
    for label, group in zip(labels, groups):
        group_counts[label].add(group)

    insufficient = {
        code: len(group_counts.get(code, set()))
        for code in CATEGORIES
        if len(group_counts.get(code, set()))
        < minimum_train_groups_per_class + minimum_validation_groups_per_class
    }
    if insufficient:
        details = ", ".join(f"{code}={count}" for code, count in insufficient.items())
        raise ValueError(
            "Insufficient independent groups for an 80/20 split "
            f"(need at least {minimum_train_groups_per_class + minimum_validation_groups_per_class} per class): {details}"
        )

    splitter = StratifiedGroupKFold(
        n_splits=n_splits,
        shuffle=True,
        random_state=seed,
    )
    all_indices = set(range(len(records)))
    candidates = []
    for fold, (train_indices, validation_indices) in enumerate(
        splitter.split(range(len(records)), labels, groups)
    ):
        train_set = set(int(index) for index in train_indices)
        validation_set = set(int(index) for index in validation_indices)
        train_group_counts = {
            code: len({groups[index] for index in train_set if labels[index] == code})
            for code in CATEGORIES
        }
        validation_group_counts = {
            code: len({groups[index] for index in validation_set if labels[index] == code})
            for code in CATEGORIES
        }
        if any(train_group_counts[code] < minimum_train_groups_per_class for code in CATEGORIES):
            continue
        if any(validation_group_counts[code] < minimum_validation_groups_per_class for code in CATEGORIES):
            continue
        score = sum(
            abs(
                sum(labels[index] == code for index in validation_set)
                - sum(labels[index] == code for index in all_indices) * validation_ratio
            )
            / max(1, sum(labels[index] == code for index in all_indices))
            for code in CATEGORIES
        )
        candidates.append((score, fold, train_set, validation_set))

    if not candidates:
        raise ValueError(
            "No stratified group split met the per-class train/validation minimums; "
            "increase class data or lower the explicitly documented minimums."
        )
    _, _, train_set, validation_set = min(candidates, key=lambda item: (item[0], item[1]))
    if train_set & validation_set:
        raise AssertionError("Group leakage detected between train and validation")

    train_records = [record for index, record in enumerate(records) if index in train_set]
    validation_records = [record for index, record in enumerate(records) if index in validation_set]
    assert_class_support(train_records, validation_records)
    return train_records, validation_records


def assert_class_support(
    train_records: Iterable[dict],
    validation_records: Iterable[dict],
) -> None:
    """Fail loudly unless all 12 categories occur in both unaugmented splits."""
    train_counts = Counter(
        _require_canonical_label(record["label"])
        for record in train_records
    )
    validation_counts = Counter(
        _require_canonical_label(record["label"])
        for record in validation_records
    )
    missing = [
        f"{code}(train={train_counts.get(code, 0)}, validation={validation_counts.get(code, 0)})"
        for code in CATEGORIES
        if not train_counts.get(code) or not validation_counts.get(code)
    ]
    if missing:
        raise ValueError("Every category must have train and validation samples: " + ", ".join(missing))


def make_receipt_short_forms(records: Iterable[dict], seed: int) -> list[dict]:
    """Generate one deterministic receipt-style view per held-out/base product."""
    short_records = []
    for record in records:
        result = dict(record)
        record_seed = int(stable_id(f"{seed}:{record.get('group_id')}:{record.get('item_text')}"), 16)
        short_text, store_name = synthesize_receipt_short_form(
            normalize_text(record.get("item_text")),
            store_name=normalize_text(record.get("store_name")),
            rng=random.Random(record_seed),
        )
        result["item_text"] = short_text
        result["store_name"] = store_name
        result["is_synthetic"] = True
        result["variant"] = "receipt_short_form"
        short_records.append(result)
    return short_records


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
