"""Build English DistilBERT item data. Requires pyarrow. Paths are relative to the repo."""
import argparse
from collections import Counter, defaultdict
import hashlib
import heapq
import json
from pathlib import Path
import random
import re
import unicodedata

import pyarrow.parquet as pq


# Require a recognizable item type as well as the catalog tag. OFF's English
# name field sometimes contains another language or only a marketing name.
NAME_HINTS = {
    "C01": r"apples?|bananas?|grapes?|pears?|peaches|peach|plums?|apricots?|mango(?:es)?|avocados?|kiwis?|lemons?|limes?|oranges?|mandarins?|clementines?|pineapples?|melons?|watermelons?|grapefruits?|cherries|(?:blue|black|straw|rasp)berr(?:y|ies)|nectarines?|papayas?|pomegranates?",
    "C02": r"carrots?|onions?|celery|spinach|lettuce|broccoli|cauliflower|cucumbers?|cabbages?|peppers?|tomato(?:es)?|potato(?:es)?|kale|arugula|mushrooms?|zucchini|asparagus|eggplants?|aubergines?|leeks?|radishes|green beans|sweetcorn|brussels sprouts",
    "C03": r"vegetables?|veggies|peas|green beans|spinach|broccoli|cauliflower|carrots?|sweetcorn|corn|edamame|okra|brussels sprouts",
    "C04": r"tuna|sardines?|salmon|bacon|salami|ham|pork|beef|fillets?|chicken breast|cod|haddock|trout|turkey",
    "C05": r"milk|yog[hu]*rts?|cheese|cheddar|gouda|mozzarella|ricotta|butter|eggs?|tofu",
    "C06": r"bread|baguettes?|flour|oats?|oatmeal|rice|cakes?|cookies?|biscuits?|chocolates?|cand(?:y|ies)|cereal|croissants?|brownies?",
    "C07": r"pasta|macaroni|linguine|penne|noodles?|spaghetti|ramen|fusilli|pizzas?|tagliatelle|instant rice|instant mashed potatoes",
    "C08": r"juices?|water",
    "C09": r"oil|vinegar|mustard|mayonnaise|mayo|ketchup|soy sauce|peanut butter|jam|marmalade",
    "C12": r"shampoo|soap|toothpaste|deodorant|shower gel|body lotion|hand cream|face cream|lipstick",
}
HINTS = {k: re.compile(r"\b(?:" + pattern + r")\b", re.I) for k, pattern in NAME_HINTS.items()}
UNSUITABLE = {
    "C01": r"flavou?r|candy|sauce|snack|bar\b|pie\b|gumm|chocolate|yogurt",
    "C02": r"sauce|soup|kit\b|pizza|bacon|cheese|chips|crisps|fries|seasoned|pickles",
    "C03": r"sauce|soup|pizza|chicken|cheese|rice|fries|salad|beef",
    "C04": r"spag[ah]?etti|pasta|sandwich|pizza|salad|spread|cakes?|soup|plant.based|meat.free|vegan",
    "C05": r"plant.based|dairy.free|vegan|coconut|almond|oat milk|soy milk|(?:peanut|cashew|apple) butter|coffee|smoothie|chocolate bar",
    "C08": r"squash|cordial|concentrate|cocktail|soda|flavou?red|soft drink|juice drink|shampoo",
}
EXCLUSIONS = {k: re.compile(pattern, re.I) for k, pattern in UNSUITABLE.items()}


def key(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def digest(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()


def jsonl(path, rows):
    with path.open("w", encoding="utf8") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


def record(source, item, store, group, category, evidence, origin):
    return dict(text=f"{store} | {item}" if store else item, label=int(category[1:]) - 1,
                category_id=category, item_text=item, store=store, source=source,
                group=group, evidence=evidence, origin=origin)


def wild_records(root, rules, out, stats):
    lookup = {key(item): cat for cat, spec in rules.items() for item in spec["items"].split("|")}
    for cat, spec in rules.items():
        for item in spec.get("more_items", "").split("|"):
            if item:
                lookup[key(item)] = cat
    labels = dict(line.strip().split(maxsplit=1)[::-1] for line in
                  (root / "class_list.txt").read_text().splitlines())
    seen_images = set()
    seen_items = {}
    review = []
    # Hash the image content to catch duplicate photos, including official test photos.
    for split in ("test", "train"):
        for line in (root / f"{split}.txt").read_text(encoding="utf8").splitlines():
            raw = json.loads(line)
            img = root / raw["file_name"]
            image_id = hashlib.sha256(img.read_bytes()).hexdigest()
            stats[f"wild_{split}_images_verified"] += 1
            duplicate = image_id in seen_images
            seen_images.add(image_id)
            if split == "test" or duplicate:
                continue
            annotations = raw["annotations"]
            store = " ".join(dict.fromkeys(a["text"].strip() for a in annotations
                             if a["label"] == int(labels["Store_name_value"]) and a["text"].strip()))
            for i, a in enumerate(annotations):
                if a["label"] != int(labels["Prod_item_value"]):
                    continue
                item = a["text"].strip()
                name = key(item)
                stats["wild_product_regions"] += 1
                origin = f'{raw["file_name"]}#{i}'
                cat = lookup.get(name)
                if not cat:
                    review.append(dict(item_text=item, store=store, origin=origin,
                                       source="wildreceipt", reason="unmapped_or_out_of_scope"))
                elif name not in seen_items:
                    seen_items[name] = record("wildreceipt", item, store, image_id, cat,
                                              "receipt_item_dictionary", origin)
    jsonl(out / "wildreceipt_review.jsonl", review)
    stats["wild_review_regions"] = len(review)
    return seen_items


def catalog_records(root, rules, wild, cap, stats):
    tags_to_class = {f"en:{tag}": cat for cat, spec in rules.items() for tag in spec["tags"]}
    pools = defaultdict(dict)
    priorities = defaultdict(list)
    seen = {}
    conflicts = set()
    # Exclude composite foods and misleading preservation states in broad ancestor tags.
    mixed = {"en:meals", "en:sandwiches", "en:food-supplements", "en:pet-food",
             "en:pizzas", "en:soups", "en:salads"}
    altered = re.compile(r"frozen|dried|canned|candied|puree|purée|concentrate|juice|smoothie|pickled|powder", re.I)
    for part in ("food", "beauty"):
        file = pq.ParquetFile(root / f"{part}.parquet")
        stats[f"off_{part}_rows"] = file.metadata.num_rows
        for batch in file.iter_batches(batch_size=8192, columns=["code", "product_name", "lang", "categories_tags"]):
            codes, names, langs, tagsets = (col.to_pylist() for col in batch.columns)
            for code, entries, lang, tags in zip(codes, names, langs, tagsets):
                hits = {tags_to_class[tag]: tag for tag in tags or () if tag in tags_to_class}
                if len(hits) != 1 or not code:
                    continue
                cat, tag = next(iter(hits.items()))
                if (part == "beauty") != (cat == "C12"):
                    continue
                tagset = set(tags)
                if mixed & tagset and not (cat == "C07" and "en:frozen-pizzas" in tagset):
                    continue
                by_lang = {e["lang"]: (e["text"] or "").strip() for e in entries or () if e}
                item = by_lang.get("en") or (by_lang.get("main") if lang == "en" else "")
                if not item or not re.search("[A-Za-z]", item) or len(item) > 180 or len(key(item)) < 3:
                    continue
                if not HINTS[cat].search(item) or (cat in EXCLUSIONS and EXCLUSIONS[cat].search(item)):
                    continue
                if cat in ("C01", "C02") and (altered.search(item) or
                        any(altered.search(t) for t in tagset)):
                    continue
                name = key(item)
                if name in wild:
                    continue
                if seen.setdefault(name, cat) != cat:
                    conflicts.add(name)
                    continue
                stats[f"off_{cat}_eligible_rows"] += 1
                rank = int(digest(name), 16)
                pool, heap = pools[cat], priorities[cat]
                if name in pool or (len(pool) >= cap and rank >= -heap[0][0]):
                    continue
                if len(pool) >= cap:
                    del pool[heapq.heappop(heap)[1]]
                heapq.heappush(heap, (-rank, name))
                pool[name] = record("openfoodfacts", item, "", f"off:{code}", cat, tag, f"{part}:{code}")
    stats["off_conflicting_names_excluded"] = len(conflicts)
    return [r for pool in pools.values() for name, r in pool.items() if name not in conflicts]


def split_rows(rows):
    # Group by receipt or barcode and seek class/source coverage in both splits.
    groups = sorted({r["group"] for r in rows})
    strata = Counter((r["source"], r["label"]) for r in rows)
    rng = random.Random(441)
    best = float("inf")
    for _ in range(160):
        validation = set(rng.sample(groups, max(1, round(len(groups) * .15))))
        counts = Counter((r["source"], r["label"]) for r in rows if r["group"] in validation)
        score = sum(abs(counts[k] / n - .15) + (2 if n >= 3 and not 0 < counts[k] < n else 0)
                    for k, n in strata.items())
        if score < best:
            best, selected = score, validation
    train = [r for r in rows if r["group"] not in selected]
    valid = [r for r in rows if r["group"] in selected]
    for field in ("group", "item_text"):
        assert not {key(r[field]) for r in train} & {key(r[field]) for r in valid}
    for split in (train, valid):
        assert {r["label"] for r in split} == set(range(12))
        rng.shuffle(split)
    return train, valid


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wild", type=Path, default=Path("../wildreceipt/wildreceipt"))
    p.add_argument("--off", type=Path, default=Path("../openfoodfacts"))
    p.add_argument("--out", type=Path, default=Path("data/classification"))
    p.add_argument("--catalog-cap", type=int, default=400)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rules = json.loads(Path(__file__).with_name("classification_rules.json").read_text(encoding="utf8"))
    stats = Counter()
    wild = wild_records(args.wild, rules, args.out, stats)
    catalog = catalog_records(args.off, rules, wild, args.catalog_cap, stats)
    train, valid = split_rows(list(wild.values()) + catalog)
    summary = {}
    for name, rows in (("train", train), ("validation", valid)):
        jsonl(args.out / f"{name}.jsonl", rows)
        summary[name] = {cat: dict(Counter(r["source"] for r in rows if r["category_id"] == cat))
                         for cat in rules}
    mapping = {int(k[1:]) - 1: {"category_id": k, "name": v["name"]} for k, v in rules.items()}
    snapshot = json.loads((args.off / "snapshot.json").read_text(encoding="utf-8-sig"))
    report = dict(off_revision=snapshot["revision"], off_cap_per_class=args.catalog_cap,
                  labels=mapping, distribution=summary, audit=stats)
    (args.out / "manifest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
    print(f"Train {len(train)}, validation {len(valid)}, WildReceipt {len(wild)}, OFF {len(catalog)}")


if __name__ == "__main__":
    main()
