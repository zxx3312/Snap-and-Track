"""Rebuild the item data and the receipt reference under label scheme v4 (N01-N12).

Existing v2 rows keep their split and are mapped to the new classes. Open Food Facts
supplies new prepared-meal, meat, ice-cream and crisp rows. Requires pyarrow.
Run from the repository root.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

import pyarrow.parquet as pq

from build_item_classification import digest, jsonl, key, record


RUN = Path("runs/paddle_layout_20261209_202137_053ddb")
NAMES = {
    "N01": "Fresh fruit", "N02": "Fresh vegetables", "N03": "Frozen vegetables", "N04": "Meat, poultry and seafood",
    "N05": "Dairy, eggs and tofu", "N06": "Bread, cereal and grains", "N07": "Desserts, candy and ice cream",
    "N08": "Instant noodles, pasta, canned food and snacks", "N09": "Drinks", "N10": "Condiments, sauces and cooking oil",
    "N11": "Prepared food and meals", "N12": "Non-food",
}
# Old classes that move as a whole. C06 and C07 are split below.
WHOLE = {"C01": "N01", "C02": "N02", "C03": "N03", "C04": "N04", "C05": "N05", "C08": "N09",
         "C09": "N10", "C10": "N11", "C11": "N11", "C12": "N12"}
GRAIN_TAGS = {"en:breads", "en:breakfast-cereals", "en:rices", "en:flours", "en:rolled-oats"}
SHELF_TAGS = {"en:instant-noodles", "en:dry-pastas", "en:instant-mashed-potatoes"}
# Reviewed C07 catalog rows carry a written reason as evidence. These mark shelf goods;
# the remaining reasons describe prepared dishes, sides and ready rice.
SHELF_REASONS = ("罐头", "膨化零食", "咸味零食")
WILD_GRAIN = """ITALIANFRENCHBREAD|STEELCUTOATS|BUTRCROISSANT|WhiteBread|GVA/PFLOUR|SLICEBREAD|PanBread|
    OATS|SOFT10GRAINBREAD|UDISBREAD|CUBWHITEBREAD|AllPurposeFlour|CROISSANT|ButteryCroissant|
    RedbeanBread|OldFashionedOats"""
WILD_MEALS = "TOTINOSPIZZA|FROZENPIZZA"
# Receipt reference rows that need a decision of their own.
TEST_GRAIN = """page_0015-7 page_0020-10 page_0022-23 page_0024-24 page_0024-35 page_0024-39 page_0030-11
    page_0033-5 page_0039-5 page_0039-73 page_0051-4 page_0051-73 page_0065-5 page_0119-12"""
TEST_SNACK = "page_0024-7"
TEST_MEALS = "page_0024-43 page_0039-16 page_0043-3 page_0051-15 page_0111-40"

NOT_ENGLISH = re.compile(r"[^\x00-\x7f]")
# New catalog samples: class, name, tags, required words, cap.
SAMPLES = [
    ("N11", "meals", {"en:meals", "en:meals-with-meat", "en:meals-with-chicken", "en:pasta-dishes",
                      "en:rice-dishes", "en:dumplings"},
     r"chicken|beef|pork|shrimp|curry|masala|lasagn[ae]|burritos?|enchiladas?|tacos?|quesadillas?|"
     r"dumplings?|gyoza|fried rice|stir.fry|teriyaki|noodles?|ravioli|tortellini|mac(?:aroni)? (?:and|&|n) cheese|"
     r"meatballs?|pot pie|stew|casserole|bowl|dinner|meal|pad thai|risotto|paella|biryani", 220),
    ("N11", "sandwiches", {"en:sandwiches"},
     r"sandwich(?:es)?|burgers?|wraps?|subs?|panini|hot dogs?|cheesesteak|club|blt", 100),
    ("N11", "salads", {"en:prepared-salads"}, r"salads?|coleslaw|slaw", 40),
    ("N11", "pizzas", {"en:pizzas"}, r"pizzas?|calzones?", 40),
    ("N04", "meats", {"en:meats", "en:sausages", "en:bacon", "en:poultries", "en:hams"},
     r"bacon|sausages?|steaks?|chops?|ribs|ribeye|sirloin|roast|loin|franks?|ham|"
     r"ground (?:beef|pork|turkey|chicken)|chicken (?:breasts?|thighs?|wings|drumsticks|tenders?|tenderloins)|"
     r"pork (?:belly|shoulder)|turkey breast|bratwurst|kielbasa|chorizo", 220),
    ("N04", "seafood", {"en:seafood"}, r"shrimps?|prawns?|scallops|clams?|crab|tilapia|catfish|squid", 50),
    ("N07", "ice cream", {"en:ice-creams"},
     r"ice cream|gelato|sorbet|frozen custard|mochi|popsicles?|ice pops?|frozen yogurt|sherbet", 120),
    ("N08", "crisps", {"en:crisps"}, r"chips|crisps|pretzels|puffs|popcorn", 100),
]
BLOCK_TAGS = {"en:canned-foods", "en:soups", "en:baby-foods", "en:sauces", "en:pet-food",
              "en:food-supplements", "en:meat-analogues", "en:plant-based-meat-substitutes"}
BLOCK_NAMES = {
    "N11": r"sauce|mix\b|seasoning|kit\b|broth|stock\b|canned|condensed|baby|dressing|shells?\b|crust|dough|bread\b|buns?\b",
    "N04": r"jerky|snack|sticks?\b|pizza|sandwich|soup|salad|meal|pasta|rice|noodle|sauce|broth|gravy|pie\b|"
           r"burgers?|canned|flavou?red|chips|crisps|plant.based|vegan|meatless|vegetarian|veggie|seasoning|"
           r"dog\b|cat\b|biscuits?|croissant|wrap|burrito|pocket|egg|bites|dip\b|spread|lunch|cheese",
    "N07": r"cones?\b(?! )|topping|syrup|mix\b|maker|sauce",
    "N08": r"chocolate|cookie|banana|apple|fries|ketchup|cake|ice cream|kale|coconut|dip\b",
}


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def names(text):
    return set(key(item) for item in text.split("|"))


def new_class(row):
    old, tag = row["category_id"], row["evidence"]
    if old in WHOLE:
        return WHOLE[old]
    if row["source"] == "wildreceipt":
        item = key(row["item_text"])
        if old == "C06":
            return "N06" if item in names(WILD_GRAIN) else "N07"
        return "N11" if item in names(WILD_MEALS) else "N08"
    if old == "C06":
        return "N06" if tag in GRAIN_TAGS else "N07"
    if tag == "en:frozen-pizzas":
        return "N11"
    if tag in SHELF_TAGS or any(word in tag for word in SHELF_REASONS):
        return "N08"
    return "N11"


def catalog_samples(off, taken, old_tags):
    """Hash-ranked samples per SAMPLES entry, skipping names already used or ambiguous."""
    specs = [(cat, name, tags, re.compile(rf"\b(?:{words})\b", re.I),
              re.compile(BLOCK_NAMES[cat], re.I), cap) for cat, name, tags, words, cap in SAMPLES]
    wanted = set().union(*(s[2] for s in specs))
    found = [dict() for _ in specs]
    owner = {}
    file = pq.ParquetFile(off / "food.parquet")
    for batch in file.iter_batches(batch_size=8192, columns=["code", "product_name", "lang", "categories_tags"]):
        for code, entries, lang, tags in zip(*(col.to_pylist() for col in batch.columns)):
            if lang != "en" or not code or not tags or not wanted.intersection(tags):
                continue
            tagset = set(tags)
            item = next(((e["text"] or "").strip() for e in entries or () if e and e["lang"] == "en"), "")
            name = key(item)
            if not 3 <= len(name) or len(item) > 80 or NOT_ENGLISH.search(item) or name in taken:
                continue
            if tagset & BLOCK_TAGS:
                continue
            hits = [i for i, s in enumerate(specs) if s[2] & tagset and s[3].search(item) and not s[4].search(item)]
            # A product tagged for one of the existing classes stays out, frozen pizza excepted.
            others = (tagset & old_tags) - {"en:frozen-pizzas"}
            if len({specs[i][0] for i in hits}) != 1 or others and not specs[hits[0]][2] & old_tags:
                continue
            i = hits[0]
            if owner.setdefault(name, i) != i:
                continue
            found[i][name] = record("openfoodfacts", item, "", f"off:{code}", specs[i][0],
                                    sorted(specs[i][2] & tagset)[0], f"food:{code}")
    rows = []
    for (cat, name, *_, cap), pool in zip(specs, found):
        chosen = sorted(pool, key=lambda n: digest(n))[:cap]
        print(f"{cat} {name}: {len(pool)} eligible, {len(chosen)} sampled")
        rows += [dict(pool[n], sample=name) for n in chosen]
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=Path("data/classification_v2"))
    p.add_argument("--out", type=Path, default=Path("data/classification_v4"))
    p.add_argument("--off", type=Path, default=Path("../openfoodfacts"))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    ids = list(NAMES)
    splits = {s: read(args.base / f"{s}.jsonl") for s in ("train", "validation")}
    for rows in splits.values():
        for r in rows:
            r["old_category_id"] = r["category_id"]
            r["category_id"] = new_class(r)
    taken = {key(r["item_text"]) for rows in splits.values() for r in rows}
    rules = json.loads(Path(__file__).with_name("classification_rules.json").read_text(encoding="utf8"))
    old_tags = {f"en:{tag}" for spec in rules.values() for tag in spec["tags"]}
    added = catalog_samples(args.off, taken, old_tags)
    for r in added:
        # Barcodes decide the split, so a product never appears on both sides.
        split = "validation" if int(digest(r["group"]), 16) % 100 < 15 else "train"
        splits[split].append(r)
    manifest = json.loads((args.base / "manifest.json").read_text(encoding="utf8"))
    manifest.update(parent=str(args.base), guidelines="label scheme v4",
                    labels={str(i): dict(category_id=c, name=NAMES[c]) for i, c in enumerate(ids)},
                    added_catalog_rows=dict(Counter(f'{r["category_id"]} {r["sample"]}' for r in added)), splits={})
    for split, rows in splits.items():
        for r in rows:
            r["label"] = ids.index(r["category_id"])
        rows.sort(key=lambda r: digest(r["origin"]))
        assert {r["label"] for r in rows} == set(range(12))
        jsonl(args.out / f"{split}.jsonl", rows)
        by_source = defaultdict(Counter)
        for r in rows:
            by_source[r["source"]][r["category_id"]] += 1
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources={s: dict(sorted(c.items())) for s, c in by_source.items()},
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    for field in ("group", "item_text"):
        assert not {key(r[field]) for r in splits["train"]} & {key(r[field]) for r in splits["validation"]}
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")

    reference = read(RUN / "receipt154_item_reference_v2.jsonl")
    special = {**dict.fromkeys(TEST_GRAIN.split(), "N06"), TEST_SNACK: "N08",
               **dict.fromkeys(TEST_MEALS.split(), "N11")}
    for r in reference:
        old = r["gold_label"]
        if old:
            r["old_gold_label"] = old
            r["gold_label"] = special.get(r["item_id"]) or WHOLE.get(old) or {"C06": "N07", "C07": "N08"}[old]
    jsonl(RUN / "receipt154_item_reference_v4.jsonl", reference)
    scored = Counter(r["gold_label"] for r in reference if r["score_classifier"])
    print({s: len(rows) for s, rows in splits.items()}, "new catalog rows", len(added))
    print("receipt reference", dict(sorted(scored.items())), sum(scored.values()))


if __name__ == "__main__":
    main()
