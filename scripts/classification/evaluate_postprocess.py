"""Score an item classifier with and without the receipt-level corrections.

Merchant names come from the LayoutLMv3 fields of each page (label MERCHANT), as they
would at inference. Run from the repository root.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from sklearn.metrics import f1_score
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from item_prices import Prices, page_prices
from postprocess_items import LABELS, Brands, StoreTypes, adjust


RUN = Path("runs/paddle_layout_20261209_202137_053ddb")
VARIANTS = {"model": (False, False), "brand": (True, False), "context": (False, True), "brand+context": (True, True)}


def probabilities(model_dir, texts):
    tok = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir, local_files_only=True).eval()
    model.to("cuda" if torch.cuda.is_available() else "cpu")
    assert [model.config.id2label[i] for i in range(12)] == LABELS
    out = []
    with torch.inference_mode():
        for i in range(0, len(texts), 64):
            batch = tok(texts[i:i + 64], padding=True, truncation=True, max_length=96, return_tensors="pt").to(model.device)
            out += model(**batch).logits.float().softmax(1).cpu().tolist()
    return out


def merchant(page_dir):
    path = page_dir / "fields.json"
    if not path.exists():
        return ""
    return " ".join(t["text"] for t in json.loads(path.read_text(encoding="utf8"))["tokens"] if t["label"] == "MERCHANT")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", required=True, help="Model name under models/ and results/.")
    p.add_argument("--reference", type=Path, default=RUN / "receipt154_item_reference_v4.jsonl")
    p.add_argument("--brands", type=Path, default=Path("data/brand_table/brands.json"))
    p.add_argument("--stores", type=Path, default=Path("data/store_types/store_keywords.json"))
    p.add_argument("--prices", type=Path, default=None, help="Price table; adds the price variants.")
    p.add_argument("--store-input", action="store_true", help="The model reads item and store (v12).")
    p.add_argument("--no-store", action="store_true",
                   help="Ablation: hide the store name from the model and from the receipt context.")
    args = p.parse_args()
    table = Prices(args.prices) if args.prices else None
    variants = {name: (*flags, None) for name, flags in VARIANTS.items()}
    if table:
        variants["price"] = (False, False, table)
        if args.store_input:
            variants["price+brand"] = (True, False, table)
        variants["price+brand+context"] = (True, True, table)
    final = list(variants)[-1]
    rows = [json.loads(line) for line in args.reference.read_text(encoding="utf8").splitlines()]
    scored = [r for r in rows if r["score_classifier"]]
    merchants = {page: merchant(args.reference.parent / f"page_{page:04d}") for page in dict.fromkeys(r["page"] for r in scored)}
    if args.no_store:
        merchants = dict.fromkeys(merchants, "")
    texts = [r["layout_text"] for r in scored]
    if args.store_input:
        from build_store_input import model_text, segmenter
        segment = segmenter()
        texts = [model_text(t, merchants[r["page"]], segment) for t, r in zip(texts, scored)]
    probs = probabilities(Path("models") / args.run, texts)
    pages = defaultdict(list)
    for r, pr in zip(scored, probs):
        pages[r["page"]].append((r, pr))
    brands, stores = Brands(args.brands), StoreTypes(args.stores)
    results = {name: {} for name in variants}
    prices = {}
    if table:
        for page, items in pages.items():
            prices.update(page_prices(args.reference.parent / f"page_{page:04d}", [r for r, _ in items]))
    evidence = {}
    for page, items in pages.items():
        receipt = dict(merchant=merchants[page], items=[
            dict(text=r["layout_text"], probs=pr, price=prices.get(r["item_id"])) for r, pr in items])
        for name, (use_brand, use_context, use_price) in variants.items():
            for (r, _), res in zip(items, adjust(receipt, brands, stores, use_brand, use_context, use_price)):
                results[name][r["item_id"]] = res
                if name == final:
                    evidence[r["item_id"]] = {k: v for k, v in res.items() if k not in ("probs", "label")}
    gold = [r["gold_label"] for r in scored]
    base = [results["model"][r["item_id"]]["label"] for r in scored]
    summary = {}
    for name in variants:
        pred = [results[name][r["item_id"]]["label"] for r in scored]
        fixed = [r for r, g, b, q in zip(scored, gold, base, pred) if b != g and q == g]
        broken = [r for r, g, b, q in zip(scored, gold, base, pred) if b == g and q != g]
        summary[name] = dict(
            correct=sum(g == q for g, q in zip(gold, pred)), accuracy=sum(g == q for g, q in zip(gold, pred)) / len(gold),
            macro_f1=f1_score(gold, pred, labels=LABELS, average="macro", zero_division=0),
            class_f1=dict(zip(LABELS, f1_score(gold, pred, labels=LABELS, average=None, zero_division=0).round(3).tolist())),
            fixed=len(fixed), broken=len(broken),
            fixed_items=sorted(Counter(f'{r["layout_text"]} ({r["gold_label"]})' for r in fixed).items()),
            broken_items=sorted(Counter(f'{r["layout_text"]} ({r["gold_label"]}->{results[name][r["item_id"]]["label"]})'
                                        for r in broken).items()))
    store_types = Counter(stores(m) for m in merchants.values())
    meta = dict(model=args.run, reference=str(args.reference), brands=str(args.brands), stores=str(args.stores),
                items=len(scored), pages=len(pages), page_store_types={str(k): v for k, v in store_types.items()},
                items_with_brand=sum("brand" in e for e in evidence.values()),
                items_with_store_type=sum("store_type" in e for e in evidence.values()),
                items_with_neighbour_type=sum("neighbour_type" in e for e in evidence.values()))
    if table:
        meta.update(prices=str(args.prices), items_with_price=sum(v is not None for v in prices.values()))
    out = (Path("results") / args.run / ("receipt154_" + args.reference.stem.rsplit("_", 1)[-1])
           / f'postprocess_{args.stores.stem}{"_price" if table else ""}{"_no_store" if args.no_store else ""}')
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(dict(meta=meta, variants=summary), ensure_ascii=False, indent=2),
                                      encoding="utf8")
    with (out / "predictions.jsonl").open("w", encoding="utf8") as f:
        for r in scored:
            f.write(json.dumps(dict(item_id=r["item_id"], page=r["page"], layout_text=r["layout_text"],
                                    merchant=merchants[r["page"]], gold_label=r["gold_label"],
                                    model=results["model"][r["item_id"]]["label"],
                                    final=results[final][r["item_id"]]["label"],
                                    **({"price": prices[r["item_id"]]} if table else {}), **evidence[r["item_id"]]),
                               ensure_ascii=False) + "\n")
    print(json.dumps(meta, ensure_ascii=False))
    for name, s in summary.items():
        print(f'{name:19s} {s["correct"]}/{len(scored)} accuracy {s["accuracy"]:.4f} macro-F1 {s["macro_f1"]:.4f} '
              f'fixed {s["fixed"]} broken {s["broken"]}')


if __name__ == "__main__":
    main()
