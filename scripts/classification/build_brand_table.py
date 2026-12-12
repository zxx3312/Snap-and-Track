"""Build a brand -> N01-N12 table from Open Food Facts. Requires pyarrow.

A brand is kept when it has enough products and most of them fall in one class. Run
from the repository root.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import pyarrow.parquet as pq


# Open Food Facts category tags for each class. A product must hit exactly one class.
TAGS = {
    "N01": "fresh-fruits",
    "N02": "fresh-vegetables",
    "N03": "frozen-vegetables",
    "N04": "meats fishes seafood poultries sausages hams bacon",
    "N05": "dairies milks cheeses yogurts eggs tofu butters creams fermented-milk-products",
    "N06": "breads breakfast-cereals flours rices cereal-grains",
    "N07": "sweet-snacks biscuits-and-cakes chocolates candies ice-creams desserts confectioneries",
    "N08": "instant-noodles pastas salty-snacks canned-foods crisps",
    "N09": "beverages",
    "N10": "condiments sauces fats vegetable-oils spices",
    "N11": "meals sandwiches pizzas prepared-salads",
}
TAG_CLASS = {f"en:{tag}": cls for cls, tags in TAGS.items() for tag in tags.split()}


def brand_key(text):
    """Lower-case words of a brand tag or name, e.g. 'xx:haagen-dazs' -> 'haagen dazs'."""
    text = re.sub(r"^[a-z]{2}:", "", text.lower()).replace("-", " ")
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text).split())


def product_class(part, tags):
    if part == "beauty":
        return "N12"
    hits = {TAG_CLASS[t] for t in tags or () if t in TAG_CLASS}
    if hits == {"N05", "N09"}:  # Milk drinks are tagged as both.
        hits = {"N05"}
    return hits.pop() if len(hits) == 1 else None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--off", type=Path, default=Path("../openfoodfacts"))
    p.add_argument("--out", type=Path, default=Path("data/brand_table/brands.json"))
    p.add_argument("--min-products", type=int, default=20)
    p.add_argument("--min-purity", type=float, default=0.7)
    args = p.parse_args()
    counts = defaultdict(Counter)
    words = Counter()
    for part in ("food", "beauty"):
        file = pq.ParquetFile(args.off / f"{part}.parquet")
        for batch in file.iter_batches(batch_size=16384, columns=["brands_tags", "categories_tags", "product_name"]):
            for brands, tags, names in zip(*(c.to_pylist() for c in batch.columns)):
                for e in names or ():
                    if e and e["lang"] == "en" and e["text"]:
                        words.update(set(re.findall(r"[a-z]{3,}", e["text"].lower())))
                cls = product_class(part, tags) if brands else None
                if cls:
                    for b in {brand_key(b) for b in brands}:
                        if len(b.replace(" ", "")) >= 4:
                            counts[b][cls] += 1
    table, generic = {}, 0
    for brand, c in counts.items():
        n = sum(c.values())
        cls, k = c.most_common(1)[0]
        if n < args.min_products or k / n < args.min_purity:
            continue
        # A one-word brand that is also an everyday product word ("classic") says nothing.
        if " " not in brand and words[brand] > 3 * n:
            generic += 1
            continue
        table[brand] = dict(cls=cls, products=n, purity=round(k / n, 3))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    meta = dict(min_products=args.min_products, min_purity=args.min_purity, generic_words_dropped=generic,
                brands=len(table), by_class=dict(sorted(Counter(v["cls"] for v in table.values()).items())))
    args.out.write_text(json.dumps(dict(meta=meta, brands=dict(sorted(table.items()))), ensure_ascii=False, indent=1),
                        encoding="utf8")
    print(meta)


if __name__ == "__main__":
    main()
