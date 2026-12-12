"""Add reviewed WildReceipt item rows to an existing dataset. Run from the repository root.

The supplement is a JSONL in the training format. Each row follows its receipt image:
an image already in one split keeps its new rows there. A new image is assigned by hash,
or always to validation with --new-receipts validation.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from build_item_classification import digest, jsonl, key


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=Path("data/classification_v4"))
    p.add_argument("--added", type=Path, default=Path("data/classification_v5/wildreceipt_added.jsonl"))
    p.add_argument("--out", type=Path, default=Path("data/classification_v5"))
    p.add_argument("--new-receipts", choices=["hash", "validation"], default="hash")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    splits = {s: read(args.base / f"{s}.jsonl") for s in ("train", "validation")}
    home = {r["group"]: s for s, rows in splits.items() for r in rows}
    taken = {key(r["item_text"]) for rows in splits.values() for r in rows}
    manifest = json.loads((args.base / "manifest.json").read_text(encoding="utf8"))
    ids = [manifest["labels"][str(i)]["category_id"] for i in range(12)]
    added = Counter()
    for r in read(args.added):
        assert r["label"] == ids.index(r["category_id"]) and key(r["item_text"]) not in taken
        taken.add(key(r["item_text"]))
        held_out = args.new_receipts == "validation" or int(digest(r["group"]), 16) % 100 < 15
        split = home.get(r["group"]) or ("validation" if held_out else "train")
        splits[split].append(r)
        added[split] += 1
    manifest.update(parent=str(args.base), added_wildreceipt_rows=dict(added), splits={})
    for split, rows in splits.items():
        rows.sort(key=lambda r: digest(r["origin"]))
        jsonl(args.out / f"{split}.jsonl", rows)
        sources = {}
        for r in rows:
            sources.setdefault(r["source"], Counter())[r["category_id"]] += 1
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources={s: dict(sorted(c.items())) for s, c in sources.items()},
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    for field in ("group", "item_text"):
        assert not {key(r[field]) for r in splits["train"]} & {key(r[field]) for r in splits["validation"]}
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")
    print({s: len(rows) for s, rows in splits.items()}, "added", dict(added))


if __name__ == "__main__":
    main()
