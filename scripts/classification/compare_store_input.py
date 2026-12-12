"""Decide between item-only input (v11) and item + store input (v12) on the validation receipts.

Rule, set before training: v12 is adopted if, with all corrections and misread store names,
its accuracy over three seeds is at least one point above v11 and its macro-F1 is not lower.
v12 may drop the store-context correction, since the model has already seen the store; the
validation receipts choose. The receipt test set is not read. Run from the repository root.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score

from build_receipt_style import read
from build_store_input import misread, model_text, seeded, segmenter
from evaluate_postprocess import probabilities
from item_prices import Prices, wildreceipt_prices
from postprocess_items import LABELS, Brands, StoreTypes, adjust

VARIANTS = {"model": (False, False, False), "price+brand": (True, True, False), "price+brand+context": (True, True, True)}
DRAWS = range(1, 6)   # Simulated readings; draw 0 is in the v12 validation file and chose the epoch.


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--items", default="distilbert_items_v11_mix")
    p.add_argument("--store", default="distilbert_items_v12")
    p.add_argument("--data", type=Path, default=Path("data/classification_v12"))
    p.add_argument("--stores", type=Path, default=Path("data/store_types/store_keywords_learned.json"))
    p.add_argument("--wildreceipt", type=Path, default=Path("../wildreceipt/wildreceipt"))
    args = p.parse_args()
    rows = [r for r in read(args.data / "validation.jsonl") if r["source"] == "wildreceipt"]
    gold = np.array([r["category_id"] for r in rows])
    page = [r["origin"].split("#")[0] for r in rows]
    pages = defaultdict(list)
    for i, name in enumerate(page):
        pages[name].append(i)
    amounts = wildreceipt_prices(args.wildreceipt)
    price = [amounts.get(r["origin"]) for r in rows]
    prices, brands, stores, segment = Prices(), Brands(), StoreTypes(args.stores), segmenter()
    readings = {"clean": [r["store"] for r in rows]}
    for k in DRAWS:
        readings[f"misread {k}"] = [misread(r["store"], seeded(k, name)) if r["store"] else "" for r, name in zip(rows, page)]
    correct = {}   # (family, reading, variant) -> seeds x rows
    f1 = {}
    for family in (args.items, args.store):
        for seed in ("", "_s442", "_s443"):
            cache = {}
            for reading, names in readings.items():
                texts = [model_text(r["item_text"], s, segment) if family == args.store else r["item_text"]
                         for r, s in zip(rows, names)]
                if tuple(texts) not in cache:
                    cache[tuple(texts)] = probabilities(Path("models") / (family + seed), texts)
                probs = cache[tuple(texts)]
                for variant, (use_price, use_brand, use_context) in VARIANTS.items():
                    labels = [None] * len(rows)
                    for index in pages.values():
                        receipt = dict(merchant=names[index[0]], items=[
                            dict(text=rows[i]["item_text"], probs=probs[i], price=price[i]) for i in index])
                        for i, res in zip(index, adjust(receipt, brands, stores, use_brand, use_context,
                                                        prices if use_price else None)):
                            labels[i] = res["label"]
                    k = (family, reading.split()[0], variant)
                    correct.setdefault(k, {}).setdefault(seed, []).append(np.array(labels) == gold)
                    f1.setdefault(k, []).append(f1_score(gold, labels, labels=LABELS, average="macro", zero_division=0))
    score = {}
    print(f"{len(rows)} items, {len(pages)} receipts, {sum(bool(r['store']) for r in rows)} with a store, "
          f"{sum(v is not None for v in price)} with a price")
    for k, seeds in correct.items():
        per_seed = [np.mean(v) for v in seeds.values()]
        score[k] = np.mean(per_seed), np.mean(f1[k])
        print(f"{k[0]:26} {k[1]:8} {k[2]:20} {np.round(per_seed, 4)} accuracy {score[k][0]:.1%} macro-F1 {score[k][1]:.3f}")
    old = (args.items, "misread", "price+brand+context")
    new = max([(args.store, "misread", v) for v in ("price+brand", "price+brand+context")], key=lambda k: score[k])
    per_item = {k: np.mean([np.mean(v, 0) for v in correct[k].values()], 0) for k in (old, new)}
    diff, index, rng = per_item[new] - per_item[old], [np.array(v) for v in pages.values()], np.random.default_rng(0)
    boot = [diff[np.concatenate([index[j] for j in rng.integers(len(index), size=len(index))])].mean() for _ in range(5000)]
    gain, gain_f1 = score[new][0] - score[old][0], score[new][1] - score[old][1]
    print(f"v12 variant: {new[2]}; accuracy {gain:+.2%} [{np.percentile(boot, 2.5):+.1%}, {np.percentile(boot, 97.5):+.1%}], "
          f"macro-F1 {gain_f1:+.3f}; adopt v12: {bool(gain >= .01 and gain_f1 >= 0)}")
    meal = gold == "N11"
    for name, mask in (("prepared food", meal), ("other classes", ~meal),
                       ("no store name", np.array([not r["store"] for r in rows]))):
        print(f"  {name}: {mask.sum()} items, {per_item[old][mask].mean():.1%} -> {per_item[new][mask].mean():.1%}")
    order = np.argsort(diff)
    for title, picks in (("better", order[::-1][:15]), ("worse", order[:15])):
        print(title, [(rows[i]["item_text"], rows[i]["store"], gold[i], round(float(diff[i]), 1)) for i in picks if abs(diff[i]) > .3])


if __name__ == "__main__":
    main()
