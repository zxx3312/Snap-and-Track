"""Score item classifiers on the hand-labeled WildReceipt supermarket rows. Run from the repository root.

These rows (data/classification_v7/wildreceipt_added.jsonl) are kept out of v5 and of every
category-drop build, so they can choose the drop rate without touching the receipt test set.
Inputs are the word-separated item texts alone, as on the test set. Besides all rows, the
report covers packaged-goods rows whose text has no category word of their class
("GV RF HG"), the case the category-drop copies are meant to teach.
"""
import argparse
import json
from pathlib import Path

import torch
from sklearn.metrics import f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from build_category_drop import PATTERNS


def predict(model_dir, texts):
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir, local_files_only=True).eval()
    model.to("cuda" if torch.cuda.is_available() else "cpu")
    names = [model.config.id2label[i] for i in range(model.config.num_labels)]
    out = []
    with torch.inference_mode():
        for i in range(0, len(texts), 64):
            batch = tokenizer(texts[i:i + 64], padding=True, truncation=True, max_length=96,
                              return_tensors="pt").to(model.device)
            out += [names[j] for j in model(**batch).logits.argmax(1).tolist()]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", nargs="+", help="Names under models/.")
    p.add_argument("--dev", type=Path, default=Path("data/classification_v7/wildreceipt_added.jsonl"))
    args = p.parse_args()
    rows = [json.loads(l) for l in args.dev.read_text(encoding="utf8").splitlines()]
    texts = [r["spaced_item_text"] for r in rows]
    gold = [r["category_id"] for r in rows]
    bare = [i for i, r in enumerate(rows) if r["category_id"] in PATTERNS
            and not PATTERNS[r["category_id"]].search(r["spaced_item_text"])]
    print(f"{len(rows)} rows; {len(bare)} packaged-goods rows without a category word of their class")
    print(f"{'run':40} {'all acc':>8} {'macro-F1':>8} {'bare acc':>8} {'bare F1':>8} {'->N12':>6}")
    for run in args.runs:
        pred = predict(Path("models") / run, texts)
        bg, bp = [gold[i] for i in bare], [pred[i] for i in bare]
        wrong_n12 = sum(p == "N12" != g for g, p in zip(gold, pred))
        print(f"{run:40} {sum(g == q for g, q in zip(gold, pred)) / len(rows):8.3f} "
              f"{f1_score(gold, pred, average='macro', zero_division=0):8.3f} "
              f"{sum(g == q for g, q in zip(bg, bp)) / len(bare):8.3f} "
              f"{f1_score(bg, bp, average='macro', labels=sorted(set(bg)), zero_division=0):8.3f} {wrong_n12:6d}")


if __name__ == "__main__":
    main()
