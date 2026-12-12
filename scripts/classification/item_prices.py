"""Item prices as evidence for the class. Run from the repository root to build the price table.

Most training rows (catalog names, synthetic lines) have no price, so price is not a model
input. Instead, the prices of the WildReceipt training rows give one smoothed price curve per
class, and an item with a price has its class probabilities multiplied by
(curve of the class / average curve) ** weight. An item without a price is left unchanged.

The price of an item is the rightmost amount printed on its row. The lxe real lines also
carry amounts, but in several unmarked currencies, so they are not used.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

import numpy as np

LABELS = [f"N{i:02d}" for i in range(1, 13)]
TABLE = Path("data/price_table/prices.json")
LOW, HIGH, POINTS = .1, 400., 160
BANDWIDTH = .45     # of the log price
PRIOR_ROWS = 20     # a class with few prices is pulled toward the average curve
WEIGHT = .75        # best validation macro-F1 among 0, .25, .5, .75, 1
AMOUNT = re.compile(r"^[^\w]*\$?\s*(\d{1,4})\s*[.,]\s*(\d{2})\s*[A-Za-z*]{0,3}$")


def amount(text):
    m = AMOUNT.match(text.strip())
    return float(f"{m[1]}.{m[2]}") if m else None


def price_on_row(box, amounts):
    """Rightmost amount to the right of an item box (x0, y0, x1, y1) and on the same row."""
    x0, y0, _, y1 = box
    found = [(a[0], value) for a, value in amounts if a[0] > x0
             and min(y1, a[3]) - max(y0, a[1]) > .4 * min(max(y1 - y0, 1), max(a[3] - a[1], 1))]
    return max(found, key=lambda f: f[0])[1] if found else None


def page_prices(page_dir, rows):
    """Price per item_id for the reference rows of one page, read from its ocr.json."""
    ocr = json.loads((page_dir / "ocr.json").read_text(encoding="utf8"))
    width, height = ocr["image_size"]
    amounts = []
    for unit in ocr["units"] + ocr["lines"]:
        value = amount(unit["text"])
        if value is not None:
            x0, y0, x1, y1 = unit["box"]  # Pixels; item boxes are on a 0-1000 scale.
            amounts.append(((x0 * 1000 / width, y0 * 1000 / height, x1 * 1000 / width, y1 * 1000 / height), value))
    return {r["item_id"]: price_on_row(r["layout_candidates"][0]["box"], amounts) for r in rows}


def wildreceipt_prices(root):
    """Price per training origin ("image_files/...jpeg#region")."""
    labels = dict(line.split()[::-1] for line in (root / "class_list.txt").read_text().splitlines()
                  if len(line.split()) == 2)
    item, price = int(labels["Prod_item_value"]), int(labels["Prod_price_value"])
    out = {}
    for split in ("train", "test"):
        for line in (root / f"{split}.txt").read_text(encoding="utf8").splitlines():
            page = json.loads(line)
            boxes = [(min(a["box"][::2]), min(a["box"][1::2]), max(a["box"][::2]), max(a["box"][1::2]))
                     for a in page["annotations"]]
            amounts = [(b, amount(a["text"])) for a, b in zip(page["annotations"], boxes)
                       if a["label"] == price and amount(a["text"]) is not None]
            for i, (a, b) in enumerate(zip(page["annotations"], boxes)):
                if a["label"] == item:
                    out[f'{page["file_name"]}#{i}'] = price_on_row(b, amounts)
    return out


class Prices:
    def __init__(self, path=TABLE, weight=WEIGHT):
        table = json.loads(Path(path).read_text(encoding="utf8"))
        self.grid = np.log(table["grid"])
        self.ratio = np.array([table["ratio"][c] for c in LABELS]) ** weight

    def apply(self, probs, price):
        if not price or price <= 0:
            return list(probs)
        i = np.abs(self.grid - np.log(min(max(price, LOW), HIGH))).argmin()
        p = np.array(probs) * self.ratio[:, i]
        return (p / p.sum()).tolist()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=Path("data/classification_v10"))
    p.add_argument("--wildreceipt", type=Path, default=Path("../wildreceipt/wildreceipt"))
    p.add_argument("--out", type=Path, default=TABLE)
    args = p.parse_args()
    prices = wildreceipt_prices(args.wildreceipt)
    by_class = defaultdict(list)
    for line in (args.data / "train.jsonl").read_text(encoding="utf8").splitlines():
        r = json.loads(line)
        if r["source"] == "wildreceipt" and prices.get(r["origin"]):
            by_class[r["category_id"]].append(prices[r["origin"]])
    grid = np.geomspace(LOW, HIGH, POINTS)
    curves = {c: np.exp(-.5 * ((np.log(grid)[:, None] - np.log(np.clip(v, LOW, HIGH))[None]) / BANDWIDTH) ** 2).mean(1)
              for c, v in by_class.items()}
    average = np.mean(list(curves.values()), 0)
    ratio = {c: ((len(by_class[c]) * curves[c] + PRIOR_ROWS * average) / (len(by_class[c]) + PRIOR_ROWS) / average
                 if c in curves else np.ones(POINTS)).round(4).tolist() for c in LABELS}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(dict(
        meta=dict(data=str(args.data), rows={c: len(by_class[c]) for c in LABELS},
                  median={c: round(float(np.median(by_class[c])), 2) for c in LABELS if by_class[c]}),
        grid=grid.round(4).tolist(), ratio=ratio), indent=1), encoding="utf8")
    print(json.loads(args.out.read_text(encoding="utf8"))["meta"])


if __name__ == "__main__":
    main()
