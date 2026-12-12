"""Learn store-type keywords (restaurant / shop) from WildReceipt store names.

Each WildReceipt receipt is typed without the store name. A receipt with a tip line, or
mostly of prepared food (N11), is a restaurant; one without a tip line, with grocery items
and no prepared food, is a shop. Item classes are reviewed labels where they exist and the
item classifier elsewhere. Words of the store names that occur
almost only in one type become keywords. The receipt test set is not used.
Run from the repository root with a CUDA GPU.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from build_item_classification import key
from postprocess_items import LABELS, WORD_COUNTS, StoreTypes
from build_receipt_style import Segmenter

GROCERY = set(LABELS) - {"N09", "N11"}  # Drinks are sold everywhere.
# General store-type words and the largest US restaurant and grocery chains, written from
# general knowledge. Learned keywords take precedence; --no-seed leaves these out.
SEED = {
    "restaurant": ["restaurant", "cafe", "diner", "grill", "bistro", "kitchen", "pizzeria", "steakhouse", "sushi",
                   "buffet", "eatery", "tavern", "mcdonald", "burger king", "subway", "chipotle", "wendy",
                   "taco bell", "kfc", "starbucks", "panda express", "dunkin", "chick fil", "domino",
                   "pizza hut", "popeyes"],
    "shop": ["supermarket", "grocery", "pharmacy", "walmart", "target", "costco", "kroger", "aldi", "safeway",
             "publix", "walgreens", "cvs", "meijer", "albertsons", "whole foods", "trader joe",
             "dollar general", "home depot", "best buy"],
}


def predict(model_dir, texts):
    tok = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir, local_files_only=True).eval().cuda()
    out = []
    with torch.inference_mode():
        for i in range(0, len(texts), 256):
            batch = tok(texts[i:i + 256], padding=True, truncation=True, max_length=96, return_tensors="pt").to("cuda")
            out += [model.config.id2label[k] for k in model(**batch).logits.argmax(1).tolist()]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wild", type=Path, default=Path("../wildreceipt/wildreceipt"))
    p.add_argument("--labeled", type=Path, default=Path("data/classification_v5"))
    p.add_argument("--model", type=Path, default=Path("models/distilbert_items_v5_aug"))
    p.add_argument("--out", type=Path, default=Path("data/store_types/store_keywords.json"))
    p.add_argument("--min-receipts", type=int, default=4)
    p.add_argument("--min-purity", type=float, default=.85)
    p.add_argument("--no-seed", action="store_true", help="Use learned keywords only.")
    args = p.parse_args()
    names = dict(line.strip().split(maxsplit=1)[::-1] for line in (args.wild / "class_list.txt").read_text().splitlines())
    store_id, item_id = int(names["Store_name_value"]), int(names["Prod_item_value"])
    tip_ids = {int(names["Tips_key"]), int(names["Tips_value"])}
    gold = {}
    for split in ("train", "validation"):
        for line in (args.labeled / f"{split}.jsonl").read_text(encoding="utf8").splitlines():
            r = json.loads(line)
            if r["source"] == "wildreceipt":
                gold[(r["origin"].split("#")[0], key(r.get("raw_item_text") or r["item_text"]))] = r["category_id"]
    receipts = []
    for split in ("train", "test"):
        for line in (args.wild / f"{split}.txt").read_text(encoding="utf8").splitlines():
            raw = json.loads(line)
            store = " ".join(dict.fromkeys(a["text"].strip() for a in raw["annotations"]
                                           if a["label"] == store_id and a["text"].strip()))
            items = [a["text"].strip() for a in raw["annotations"] if a["label"] == item_id and a["text"].strip()]
            if store and items:
                tips = any(a["label"] in tip_ids for a in raw["annotations"])
                receipts.append(dict(file=raw["file_name"], store=store, items=items, tips=tips))
    segment = Segmenter(Counter(json.loads(WORD_COUNTS.read_text(encoding="utf8"))))
    todo = [(r["file"], t) for r in receipts for t in r["items"] if (r["file"], key(t)) not in gold]
    predicted = dict(zip(todo, predict(args.model, [segment(t) for _, t in todo])))
    stores = StoreTypes.__new__(StoreTypes)  # Only its tokenizer is needed here.
    stores.segment = segment
    votes = defaultdict(Counter)
    typed = Counter()
    for r in receipts:
        cats = [gold.get((r["file"], key(t))) or predicted[(r["file"], t)] for t in r["items"]]
        meal = sum(c == "N11" for c in cats) / len(cats)
        if r["tips"] or meal >= .5:
            kind = "restaurant"
        elif meal == 0 and sum(c in GROCERY for c in cats) >= 2:
            kind = "shop"
        else:
            continue
        typed[kind] += 1
        for token in stores.tokens(r["store"]):
            votes[token][kind] += 1
    keywords = {}
    for token, c in votes.items():
        n = sum(c.values())
        kind, k = c.most_common(1)[0]
        if n >= args.min_receipts and k / n >= args.min_purity:
            keywords[token] = dict(type=kind, receipts=n, purity=round(k / n, 3))
    learned = len(keywords)
    if not args.no_seed:
        for kind, entries in SEED.items():
            for entry in entries:
                keywords.setdefault(entry, dict(type=kind, receipts=0, purity=None, seed=True))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    meta = dict(learned=learned, seed=not args.no_seed, receipts_with_store=len(receipts), typed=dict(typed),
                min_receipts=args.min_receipts,
                min_purity=args.min_purity, keywords=dict(Counter(v["type"] for v in keywords.values())))
    args.out.write_text(json.dumps(dict(meta=meta, keywords=dict(sorted(keywords.items()))), ensure_ascii=False,
                                   indent=1), encoding="utf8")
    print(meta)
    for kind in ("restaurant", "shop"):
        print(kind, sorted((t for t, v in keywords.items() if v["type"] == kind), key=lambda t: -keywords[t]["receipts"]))


if __name__ == "__main__":
    main()
