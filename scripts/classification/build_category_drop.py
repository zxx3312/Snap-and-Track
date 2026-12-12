"""Add training copies of catalog rows with the product noun removed. Run from the repository root.

Receipts often print a brand and modifiers without the noun that names the product
(`GV RF HG` for reduced-fat milk). For packaged-goods classes, each OpenFoodFacts training
row that contains a category word of its class is a candidate: the category words are
removed and the product's OpenFoodFacts brand is put in front. A candidate is eligible only
if what remains still points to the row's class, through a brand of that class in the brand
table, or through a word that is mostly that class in the training rows and no category
word of another class. With probability --rate an eligible row adds its copy. Single-class
brands also get one brand-only row each, capped per class. Originals and the validation
split are unchanged.

Texts of the --exclude file (the supermarket development set) never enter the training rows.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import html
import json
from pathlib import Path
import random
import re

import pyarrow.dataset as ds

from build_item_classification import digest, jsonl, key, record
from postprocess_items import Brands, words

# Product nouns per class, written from general product knowledge. Phrases come first.
CATEGORY_WORDS = {
    "N03": "frozen|freezer|iqf",
    "N04": "chicken|beef|pork|bacon|ham|sausage|sausages|turkey|lamb|steak|steaks|salmon|shrimp|prawns|fish|"
           "fillet|fillets|meat|ribs|chops|mince|cod|tilapia|crab|lobster|hot dogs|franks|jerky",
    "N05": "sour cream|cream cheese|milk|yogurt|yoghurt|yogurts|cheese|cheddar|mozzarella|eggs|egg|butter|cream|"
           "tofu|kefir",
    "N06": "bread|loaf|bagels|bagel|buns|rolls|cereal|cereals|oats|oatmeal|flour|rice|granola|tortillas|wraps|"
           "muesli|flakes",
    "N07": "ice cream|cookies|cookie|biscuits|biscuit|chocolate|chocolates|candy|candies|cake|cakes|pudding|gum|"
           "gelato|sorbet|brownies|wafers|wafer|dessert|sweets|donuts|doughnuts|muffins",
    "N08": "noodles|noodle|ramen|pasta|spaghetti|macaroni|chips|crisps|crackers|soup|beans|tuna|sardines|"
           "popcorn|pretzels|snack|snacks",
    "N09": "juice|water|soda|tea|coffee|drink|drinks|beverage|beer|wine|cola|lemonade|smoothie",
    "N10": "peanut butter|sauce|oil|ketchup|mustard|mayonnaise|mayo|dressing|vinegar|seasoning|spice|salt|jam|"
           "jelly|preserves|spread|syrup|salsa|honey|paste",
    "N12": "body wash|paper towels|shampoo|conditioner|soap|toothpaste|detergent|cleaner|towels|tissue|tissues|"
           "wipes|lotion|deodorant|cream|wash|gel|bags|foil|batteries",
}
PATTERNS = {c: re.compile(r"\b(?:" + v.replace(" ", r"\s+") + r")\b", re.I) for c, v in CATEGORY_WORDS.items()}
NOUNS = {w for v in CATEGORY_WORDS.values() for p in v.split("|") for w in p.split()}
FILLER = {"and", "with", "of", "in", "the", "a", "for", "flavour", "flavor", "flavoured", "flavored", "style",
          "made", "from", "w"}
# Without "frozen", peas and corn read as fresh produce (N02), so only a frozen-food brand may carry N03.
BRAND_ONLY = {"N03"}
MIN_TOKEN_ROWS, MIN_TOKEN_SHARE = 8, .7
BRAND_PURITY, BRAND_PRODUCTS, BRAND_CAP = .9, 50, 40


CORPORATE = re.compile(r"[,.]?\s+\b(?:inc|co|corp|corporation|company|ltd|limited|llc|plc|gmbh|s\.?a)\b\.?", re.I)


def strip_nouns(text, cls):
    rest = PATTERNS[cls].sub(" ", text)
    if rest == text:
        return None
    tokens = [t.strip(",;:-&/") for t in rest.split()]
    tokens = [t for t in tokens if t]
    # Drop fillers left at the edges or doubled up where a noun used to be ("with and").
    tokens = [t for i, t in enumerate(tokens)
              if not (t.lower() in FILLER and (i + 1 == len(tokens) or tokens[i + 1].lower() in FILLER))]
    while tokens and tokens[0].lower() in FILLER:
        tokens.pop(0)
    return " ".join(tokens)


def clean_brand(brand):
    return " ".join(CORPORATE.sub("", brand).split()) or None


def off_brands(off, rows):
    """First listed brand per barcode, from the food and beauty catalogs."""
    wanted = defaultdict(set)
    for r in rows:
        part, code = r["origin"].split(":", 1)
        wanted[part].add(code)
    out = {}
    for part, codes in wanted.items():
        table = ds.dataset(off / f"{part}.parquet").to_table(
            columns=["code", "brands"], filter=ds.field("code").isin(sorted(codes)))
        for code, brands in zip(table["code"].to_pylist(), table["brands"].to_pylist()):
            first = clean_brand(html.unescape(brands.split(",")[0])) if brands else None
            if first:
                out[f"{part}:{code}"] = first
    return out


def class_words(rows):
    counts = defaultdict(Counter)
    for r in rows:
        for t in set(words(r["item_text"])):
            if len(t) >= 3 and t.isalpha() and t not in NOUNS and t not in FILLER:
                counts[t][r["category_id"]] += 1
    pure = {}
    for t, c in counts.items():
        cls, n = c.most_common(1)[0]
        if sum(c.values()) >= MIN_TOKEN_ROWS and n / sum(c.values()) >= MIN_TOKEN_SHARE:
            pure[t] = cls
    return pure


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=Path("data/classification_v5"))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--rate", type=float, required=True, help="Share of eligible rows that add a copy.")
    p.add_argument("--off", type=Path, default=Path("../openfoodfacts"))
    p.add_argument("--brands", type=Path, default=Path("data/brand_table/brands.json"))
    p.add_argument("--exclude", type=Path, default=Path("data/classification_v7/wildreceipt_added.jsonl"))
    args = p.parse_args()
    splits = {s: [json.loads(l) for l in (args.base / f"{s}.jsonl").read_text(encoding="utf8").splitlines()]
              for s in ("train", "validation")}
    train = splits["train"]
    taken = {key(r["item_text"]) for rows in splits.values() for r in rows}
    if args.exclude.exists():
        for line in args.exclude.read_text(encoding="utf8").splitlines():
            taken.add(key(json.loads(line)["item_text"]))
    catalog = [r for r in train if r["source"] == "openfoodfacts" and r["category_id"] in CATEGORY_WORDS]
    brand_of = off_brands(args.off, catalog)
    pure = class_words([r for r in train if r["source"] == "openfoodfacts"])
    brands = Brands(args.brands)
    stats = Counter()
    copies = []
    for r in catalog:
        cls = r["category_id"]
        rest = strip_nouns(html.unescape(r["item_text"]), cls)
        if rest is None:
            continue
        stats["with_noun"] += 1
        brand = brand_of.get(r["origin"])
        # Long brand strings are manufacturers ("Procter & Gamble Norge AS"), not what a receipt prints.
        if brand and len(brand.split()) <= 3 and not {t for t in words(brand) if len(t) >= 3} & set(words(rest)):
            text = f"{brand} {rest}"
        else:
            text = rest
        found = brands.find(text)
        by_brand = bool(found) and brands.table[found]["cls"] == cls
        by_word = cls not in BRAND_ONLY and any(pure.get(t) == cls for t in words(text))
        # A noun of another class left behind ("tuna in sunflower oil" -> "sunflower oil") would mislead.
        foreign = any(PATTERNS[o].search(text) for o in PATTERNS if o != cls)
        if not (by_brand or (by_word and not foreign)) or len(key(text)) < 3 or key(text) in taken:
            continue
        stats["eligible"] += 1
        if random.Random(int(digest(r["origin"] + "#nocat"), 16)).random() >= args.rate:
            continue
        taken.add(key(text))
        copies.append(dict(r, text=text, item_text=text, origin=r["origin"] + "#nocat", base_item_text=r["item_text"],
                           category_dropped=True, evidence=f"category words removed from: {r['item_text']}"))
    picked = defaultdict(list)
    for name, info in sorted(brands.table.items(), key=lambda kv: -kv[1]["products"]):
        cls = info["cls"]
        if (cls in CATEGORY_WORDS and info["purity"] >= BRAND_PURITY and info["products"] >= BRAND_PRODUCTS
                and len(picked[cls]) < BRAND_CAP and len(key(name)) >= 4 and key(name) not in taken
                # Table keys drop accented letters ("pr sident"); a one-letter word marks a broken name.
                and all(len(t) > 1 for t in name.split())):
            taken.add(key(name))
            row = record("brand_table", name.upper(), "", f"brand:{name}", cls,
                         f"single-class brand: {info['products']} products, purity {info['purity']:.2f}",
                         f"brand_table:{name}")
            picked[cls].append(row)
    brand_rows = [row for rows in picked.values() for row in rows]
    train += copies + brand_rows
    manifest = json.loads((args.base / "manifest.json").read_text(encoding="utf8"))
    manifest.update(parent=str(args.base), splits={}, category_drop=dict(
        rate=args.rate, rows_with_category_word=stats["with_noun"], eligible=stats["eligible"],
        copies=len(copies), copies_by_class=dict(sorted(Counter(r["category_id"] for r in copies).items())),
        brand_only_rows=len(brand_rows),
        brand_only_by_class=dict(sorted(Counter(r["category_id"] for r in brand_rows).items()))))
    args.out.mkdir(parents=True, exist_ok=True)
    for split, rows in splits.items():
        rows.sort(key=lambda r: digest(r["origin"]))
        jsonl(args.out / f"{split}.jsonl", rows)
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources=dict(Counter(r["source"] for r in rows)),
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")
    print(json.dumps(manifest["category_drop"], ensure_ascii=False))


if __name__ == "__main__":
    main()
