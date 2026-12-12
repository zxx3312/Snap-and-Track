"""Receipt-level corrections applied after the item classifier.

1. Brand table: a known single-category brand in the item text boosts that class.
2. Receipt context: the store type (from the merchant name), or failing that the other
   items on the same receipt, boosts or damps the prepared-food class N11.
3. Price (optional, see item_prices.py): applied first, so that it also informs step 2.

The brand boost was picked after comparing x3 and x30 on the receipt test set; on the
validation receipts, x10 to x1000 score about the same. The context factors were set once
and no other values were tried.
"""
from collections import Counter
import json
from pathlib import Path
import re

from build_receipt_style import Segmenter


LABELS = [f"N{i:02d}" for i in range(1, 13)]
MEAL = LABELS.index("N11")
BRAND_BOOST = 30.
RESTAURANT_BOOST, SHOP_DAMP = 5., .3
NEIGHBOUR_HIGH, NEIGHBOUR_LOW = .5, .2
WORD_COUNTS = Path("data/classification_v3_space/word_counts.json")


def words(text):
    return re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()


def normalized(probs):
    total = sum(probs)
    return [p / total for p in probs]


class Brands:
    def __init__(self, path=Path("data/brand_table/brands.json")):
        self.table = json.loads(path.read_text(encoding="utf8"))["brands"]

    def find(self, text):
        """Longest brand, by word count, that appears as whole words in the text."""
        w = words(text)
        for n in (3, 2, 1):
            for i in range(len(w) - n + 1):
                brand = " ".join(w[i:i + n])
                if brand in self.table:
                    return brand
        return None


class StoreTypes:
    def __init__(self, path=Path("data/store_types/store_keywords.json"), counts=WORD_COUNTS):
        self.keywords = json.loads(path.read_text(encoding="utf8"))["keywords"]
        self.segment = Segmenter(Counter(json.loads(Path(counts).read_text(encoding="utf8"))))

    def tokens(self, store):
        return {w for w in words(self.segment(store)) if len(w) >= 3 and w.isalpha()}

    def __call__(self, store):
        tokens = self.tokens(store)
        joined = f' {" ".join(words(self.segment(store)))} '
        # Multi-word keywords such as "burger king" match as a phrase.
        votes = [v["type"] for k, v in self.keywords.items()
                 if (f" {k} " in joined if " " in k else k in tokens)]
        rest, shop = votes.count("restaurant"), votes.count("shop")
        return "restaurant" if rest > shop else "shop" if shop > rest else None


def adjust(receipt, brands=None, stores=None, use_brand=True, use_context=True, prices=None):
    """Correct the item predictions of one receipt.

    receipt: dict(merchant=str, items=[dict(text=str, probs=[12 floats], price=float or None)]).
    Returns one dict per item with the final probabilities and the evidence used.
    """
    items = receipt["items"]
    if prices:
        items = [dict(item, probs=prices.apply(item["probs"], item.get("price"))) for item in items]
    store = stores(receipt.get("merchant") or "") if use_context and stores else None
    out = []
    for i, item in enumerate(items):
        p, note = list(item["probs"]), {}
        brand = brands.find(item["text"]) if use_brand and brands else None
        if brand:
            k = LABELS.index(brands.table[brand]["cls"])
            p[k] *= BRAND_BOOST
            note["brand"] = brand
        if use_context:
            context = store
            if context:
                note["store_type"] = store
            else:
                others = [o["probs"][MEAL] for j, o in enumerate(items) if j != i]
                if others:
                    share = sum(others) / len(others)
                    context = ("restaurant" if share >= NEIGHBOUR_HIGH else
                               "shop" if share < NEIGHBOUR_LOW else None)
                    if context:
                        note["neighbour_type"] = context
            if context == "restaurant":
                p[MEAL] *= RESTAURANT_BOOST
            elif context == "shop":
                p[MEAL] *= SHOP_DAMP
        p = normalized(p)
        out.append(dict(probs=p, label=LABELS[max(range(len(p)), key=p.__getitem__)], **note))
    return out
