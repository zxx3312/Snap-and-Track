"""Inspect and build US receipt augmentation dataset (data/classification_v2_aug)."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import shutil
import unicodedata

from huggingface_hub import HfApi, hf_hub_download


REPOS = [
    "lxe/receipt-line-items-taxonomy",
    "lxe/receipt-household-lines-odbl",
]
OUT_RAW = Path("data/external_us_receipts")
BASE_V2 = Path("data/classification_v2")
OUT_AUG = Path("data/classification_v2_aug")
RECEIPT154 = Path("runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v2.jsonl")
SEED = 441

LABELS = [f"C{i:02d}" for i in range(1, 13)]

# Non-food physical retail/household categories -> C12
C12_CATS = {
    "Cleaning & Laundry",
    "Paper & Disposables",
    "Kitchen & Home",
    "Medicine & Pharmacy",
    "Personal Care & Beauty",
    "Clothing & Shoes",
    "Electronics",
    "Home & Garden",
    "Tools & Auto",
    "Toys, Games & Books",
    "Office & School",
    "Pet Supplies",
    "Baby & Kids",
}

FRUIT_KW = (
    "apple", "banana", "berry", "berries", "strawberry", "strawberries",
    "blueberry", "blueberries", "raspberry", "raspberries", "blackberry",
    "blackberries", "grape", "orange", "citrus", "mandarin", "clementine",
    "tangerine", "lemon", "lime", "mango", "pineapple", "watermelon", "melon",
    "cantaloupe", "honeydew", "peach", "pear", "plum", "kiwi", "avocado",
    "cherry", "cherries", "papaya", "pomegranate", "grapefruit", "nectarine",
    "apricot", "fruit", "cranberry", "cranberries",
)
VEG_KW = (
    "tomato", "potato", "onion", "garlic", "carrot", "broccoli", "cauliflower",
    "lettuce", "spinach", "kale", "cabbage", "pepper", "cucumber", "zucchini",
    "squash", "mushroom", "celery", "corn", "bean", "pea", "asparagus",
    "eggplant", "radish", "beet", "ginger", "herb", "cilantro", "parsley",
    "basil", "scallion", "bok choy", "salad", "veggie", "vegetable", "greens",
    "yam", "okra", "jalapeno", "turnip", "leek", "asparagus", "artichoke",
)
MEAT_MEAL_KW = (
    "steak", "ribeye", "sirloin", "pork", "beef", "chicken", "wing", "wings",
    "duck", "lamb", "fish", "salmon", "tilapia", "shrimp", "prawn", "crab",
    "lobster", "ribs", "roast", "cutlet", "brisket", "meatball", "chop",
    "tender", "nugget", "sausage", "bacon", "turkey", "ham",
)
COMBO_MEAL_KW = (
    "combo", "meal", "burger", "cheeseburger", "sandwich", "sub", "panini",
    "wrap", "pizza", "pasta", "spaghetti", "penne", "noodle", "ramen", "pho",
    "udon", "rice", "bowl", "taco", "burrito", "quesadilla", "enchilada",
    "soup", "salad", "lunch", "dinner", "bento", "sushi", "roll", "fries",
    "platter", "plate", "gyoza", "dumpling", "bun", "toast", "pancake",
    "waffle", "omelet", "omelette", "breakfast",
)


def normalized(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def has_any(text: str, keywords: tuple[str, ...]) -> bool:
    t = f" {text.lower()} "
    return any(k in t for k in keywords)


def map_category(cat: str, name: str, label: str) -> str | None:
    desc = f"{name or ''} {label or ''}".lower()
    if cat == "Meat & Seafood":
        return "C04"
    if cat == "Dairy & Eggs":
        if any(k in desc for k in ("almond milk", "oat milk", "soy milk", "coconut milk")):
            return None
        return "C05"
    if cat == "Bakery & Bread" or cat == "Desserts":
        return "C06"
    if cat in ("Soda, Juice & Water", "Beer", "Wine", "Spirits", "Restaurant Drinks"):
        return "C08"
    if cat in C12_CATS:
        return "C12"
    if cat == "Produce":
        is_f = has_any(desc, FRUIT_KW)
        is_v = has_any(desc, VEG_KW)
        if is_f and not is_v:
            return "C01"
        if is_v and not is_f:
            return "C02"
        return None
    if cat == "Frozen":
        if any(k in desc for k in ("ice cream", "sorbet", "gelato", "popsicle", "mochi", "sundae", "frozen yogurt")):
            return "C06"
        if has_any(desc, VEG_KW) and not any(k in desc for k in ("pizza", "meal", "dinner", "bowl", "burrito", "fries")):
            return "C03"
        if any(k in desc for k in ("pizza", "meal", "waffle", "fries", "dumpling", "burrito", "nugget", "lasagna", "pasta", "mac", "entree", "pot pie")):
            return "C07"
        return None
    if cat == "Breakfast & Cereal":
        if any(k in desc for k in ("jam", "jelly", "peanut butter", "almond butter", "nutella", "spread", "syrup", "honey")):
            return "C09"
        if any(k in desc for k in ("cereal", "oat", "granola", "pancake", "waffle", "bar", "muffin")):
            return "C06"
        return None
    if cat == "Snacks & Candy":
        if any(k in desc for k in ("chip", "cracker", "pretzel", "popcorn", "puff", "cheeto", "dorito", "tortilla", "jerky", "corn nut", "trail mix", "nut", "cashew", "almond", "peanut", "pistachio")):
            return "C07"
        if any(k in desc for k in ("candy", "chocolate", "cookie", "gum", "mint", "gummy", "caramel", "brownie", "wafer", "marshmallow")):
            return "C06"
        return None
    if cat == "Deli & Prepared":
        if any(k in desc for k in ("hummus", "salsa", "dip", "guacamole")):
            return "C09"
        if any(k in desc for k in ("meal", "sandwich", "wrap", "burrito", "bowl", "salad", "sushi", "roll", "rotisserie", "mac", "soup", "entree", "chicken")):
            return "C07"
        return None
    if cat == "Pantry":
        if any(k in desc for k in ("oil", "vinegar", "sauce", "ketchup", "mustard", "mayo", "dressing", "spice", "seasoning", "salt", "cumin", "broth", "stock", "condiment", "curry", "gravy", "extract")):
            return "C09"
        if any(k in desc for k in ("pasta", "spaghetti", "penne", "macaroni", "noodle", "ramen", "udon", "canned", "tuna", "sardine", "soup", "chili", "mac & cheese", "mac and cheese")):
            return "C07"
        if any(k in desc for k in ("flour", "sugar", "rice", "oats", "baking")):
            return "C06"
        return None
    if cat == "Coffee & Tea":
        if any(k in desc for k in ("iced coffee", "cold brew", "iced tea", "frappuccino", "ready to drink", "bottled", "can")):
            return "C08"
        return None
    if cat == "Meals":
        if has_any(desc, COMBO_MEAL_KW):
            return "C11"
        if has_any(desc, MEAT_MEAL_KW):
            return "C10"
        return None
    return None


def load_records(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf8").strip()
    if not text:
        return []
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    obj = json.loads(text)
    return obj if isinstance(obj, list) else [obj]


def inspect_repos(out_dir: Path) -> None:
    api = HfApi()
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    for repo_id in REPOS:
        repo_short = repo_id.split("/")[-1]
        repo_dir = out_dir / repo_short
        repo_dir.mkdir(parents=True, exist_ok=True)
        files = api.list_repo_files(repo_id=repo_id, repo_type="dataset")
        data_files = [f for f in files if f.endswith((".json", ".jsonl", ".csv"))]
        repo_info = {"files": files, "datasets": {}}
        for rel in data_files:
            local_path = Path(
                hf_hub_download(repo_id=repo_id, filename=rel, repo_type="dataset", local_dir=str(repo_dir))
            )
            if rel.endswith("taxonomy.json"):
                continue
            rows = load_records(local_path)
            if not rows:
                continue
            cats = Counter(r.get("category") for r in rows)
            repo_info["datasets"][rel] = {
                "rows": len(rows),
                "columns": list(rows[0].keys()),
                "categories": dict(cats.most_common()),
            }
        summary[repo_id] = repo_info
    (out_dir / "inspect_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")


def build_augmented_dataset(raw_dir: Path, base_dir: Path, out_dir: Path, max_per_class: int) -> None:
    rng = random.Random(SEED)
    base_train = load_records(base_dir / "train.jsonl")
    base_val = load_records(base_dir / "validation.jsonl")
    manifest = json.loads((base_dir / "manifest.json").read_text(encoding="utf8"))

    # Anti-leakage: block anything appearing in validation or receipt154, plus existing train duplicates
    blocked_items = {normalized(r["item_text"]) for r in base_val}
    blocked_groups = {normalized(r["group"]) for r in base_val}
    if RECEIPT154.exists():
        for r in load_records(RECEIPT154):
            if r.get("layout_text"):
                blocked_items.add(normalized(r["layout_text"]))

    existing_keys = {(normalized(r.get("store", "")), normalized(r["item_text"])) for r in base_train}

    # Priority order: real_lines -> household_catalog & synthetic_off_lines -> synthetic_lines -> household_synth
    sources_ordered = [
        ("lxe_real", raw_dir / "receipt-line-items-taxonomy/data/real_lines.jsonl"),
        ("lxe_catalog", raw_dir / "receipt-household-lines-odbl/data/household_catalog.jsonl"),
        ("lxe_off_synth", raw_dir / "receipt-household-lines-odbl/data/synthetic_off_lines.jsonl"),
        ("lxe_synth", raw_dir / "receipt-line-items-taxonomy/data/synthetic_lines.jsonl"),
        ("lxe_hh_synth", raw_dir / "receipt-household-lines-odbl/data/../data/household_synth.jsonl"),
    ]
    # Fix path for household_synth
    sources_ordered[4] = ("lxe_hh_synth", raw_dir / "receipt-line-items-taxonomy/data/household_synth.jsonl")

    by_class: dict[str, list[dict]] = defaultdict(list)
    seen_aug = set(existing_keys)

    for src_tag, path in sources_ordered:
        if not path.exists():
            print(f"[WARN] missing {path}")
            continue
        rows = load_records(path)
        rng.shuffle(rows)
        for r in rows:
            if r.get("confidence", "high") == "low":
                continue
            item_text = (r.get("label") or "").strip()
            name = (r.get("name") or "").strip()
            store = (r.get("store") or "").strip()
            cat = r.get("category") or ""
            if not item_text or len(item_text) < 2:
                continue
            cid = map_category(cat, name, item_text)
            if cid is None:
                continue
            norm_item = normalized(item_text)
            if not norm_item or norm_item in blocked_items or norm_item in blocked_groups:
                continue
            key = (normalized(store), norm_item)
            if key in seen_aug:
                continue
            seen_aug.add(key)
            label_idx = LABELS.index(cid)
            text = f"{store} | {item_text}" if store else item_text
            by_class[cid].append({
                "text": text,
                "label": label_idx,
                "category_id": cid,
                "item_text": item_text,
                "store": store,
                "source": src_tag,
                "group": f"{src_tag}:{norm_item}",
                "evidence": f"lxe:{cat} ({name})" if name else f"lxe:{cat}",
                "origin": str(r.get("source") or r.get("generator") or src_tag),
                "beverage_subtype": None,
            })

    # Sample up to max_per_class per category (keeping priority order: real first)
    added_rows = []
    added_counts = {}
    for cid in LABELS:
        pool = by_class[cid]
        # Keep real_lines first, then catalog/off_synth, then synth
        real_pool = [x for x in pool if x["source"] == "lxe_real"]
        other_pool = [x for x in pool if x["source"] != "lxe_real"]
        chosen = real_pool[:max_per_class]
        if len(chosen) < max_per_class:
            chosen.extend(other_pool[: max_per_class - len(chosen)])
        added_rows.extend(chosen)
        added_counts[cid] = len(chosen)

    merged_train = base_train + added_rows
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "train.jsonl").open("w", encoding="utf8") as f:
        for r in merged_train:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    shutil.copy2(base_dir / "validation.jsonl", out_dir / "validation.jsonl")

    total_counts = Counter(r["category_id"] for r in merged_train)
    total_sources = Counter(r["source"] for r in merged_train)
    aug_manifest = {
        **manifest,
        "parent": str(base_dir),
        "augmentation": {
            "max_added_per_class": max_per_class,
            "added_total": len(added_rows),
            "added_by_class": added_counts,
        },
        "splits": {
            **manifest["splits"],
            "train": {
                "size": len(merged_train),
                "classes": {cid: total_counts[cid] for cid in LABELS},
                "sources": dict(total_sources),
            },
        },
    }
    (out_dir / "manifest.json").write_text(json.dumps(aug_manifest, ensure_ascii=False, indent=2), encoding="utf8")

    print(f"Base train: {len(base_train)} -> Augmented train: {len(merged_train)} (+{len(added_rows)})")
    print("Added per class:", json.dumps(added_counts, indent=2))
    print("Total train per class:", json.dumps({cid: total_counts[cid] for cid in LABELS}, indent=2))
    print("Sources:", json.dumps(dict(total_sources), indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-raw", type=Path, default=OUT_RAW)
    parser.add_argument("--base-dir", type=Path, default=BASE_V2)
    parser.add_argument("--out-aug", type=Path, default=OUT_AUG)
    parser.add_argument("--max-per-class", type=int, default=400)
    parser.add_argument("--inspect-only", action="store_true")
    args = parser.parse_args()
    if args.inspect_only:
        inspect_repos(args.out_raw)
    else:
        build_augmented_dataset(args.out_raw, args.base_dir, args.out_aug, args.max_per_class)


if __name__ == "__main__":
    main()
