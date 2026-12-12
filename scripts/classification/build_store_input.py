"""Add the store name to the model input: "GV RF 2 HG [SEP] walmart" (v12).

Items and labels stay those of --base. Store names come back from the WildReceipt rows and
from the raw lxe lines, whose store was dropped when v9 was built; Open Food Facts rows have
none. Half of the training rows with a store lose it, so that the model also works without
one, and half of the rest carry simulated reading errors. Every validation receipt gets
simulated errors, since its store name was typed by hand and receipts are read by OCR.
Run from the repository root.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import string

from build_item_classification import jsonl
from build_lxe_items import FILES, ROOT
from build_receipt_style import OCR, Segmenter, read
from postprocess_items import WORD_COUNTS

KEEP_STORE, NOISE = .5, .5
MAX_STORE = 60   # characters
EXTRA = ["welcome to", "thank you", "thank you for shopping", "store", "store #", "receipt", "order", "customer copy",
         "survey", "www.", ".com", "open daily", "tel", "manager"]


def segmenter():
    return Segmenter(Counter(json.loads(WORD_COUNTS.read_text(encoding="utf8"))))


def model_text(item, store, segment):
    """Model input for one item. The store goes last, so that truncation never cuts the item."""
    store = " ".join(segment(store or "").replace("[", " ").replace("]", " ").split())[:MAX_STORE].strip()
    return f"{item} [SEP] {store}" if re.search(r"[A-Za-z]{2}", store) else item


def misread(store, rng):
    """Simulated OCR and field errors: wrong characters, a lost end, unrelated words, a lost space."""
    s = store
    for _ in range(rng.choice((0, 1, 1, 2, 3))):
        if len(s) < 4:
            break
        i = rng.randrange(len(s))
        new = rng.choice((OCR.get(s[i].lower(), s[i]), OCR.get(s[i].lower(), s[i]),
                          rng.choice(string.ascii_lowercase), ""))
        s = s[:i] + new + s[i + 1:]
    if rng.random() < .25 and len(s) > 6:
        n = rng.randint(1, 3)
        s = s[n:] if rng.random() < .5 else s[:-n]
    if rng.random() < .2:
        s = s.replace(" ", "", 1)
    for _ in range(rng.choice((0, 0, 1, 2))):
        extra = rng.choice(EXTRA) + (str(rng.randint(1, 9999)) if rng.random() < .3 else "")
        s = f"{extra} {s}" if rng.random() < .5 else f"{s} {extra}"
    return s


def seeded(*parts):
    return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode("utf8")).hexdigest(), 16))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=Path("data/classification_v11_mix"))
    p.add_argument("--out", type=Path, default=Path("data/classification_v12"))
    args = p.parse_args()
    raw = {source: read(ROOT / path) for source, path in FILES.items()}
    segment = segmenter()
    manifest = json.loads((args.base / "manifest.json").read_text(encoding="utf8"))
    manifest.update(parent=str(args.base), splits={})
    args.out.mkdir(parents=True, exist_ok=True)
    stats = Counter()
    for split in ("train", "validation"):
        rows = read(args.base / f"{split}.jsonl")
        for n, r in enumerate(rows):
            if r["source"] in raw:
                r["store"] = raw[r["source"]][int(r["origin"].split(":")[1])].get("store") or ""
            store = r["store"] = (r.get("store") or "").strip()
            r["text"] = r["item_text"]
            if not store:
                continue
            stats[f"{split}_with_store"] += 1
            if split == "train":
                rng = seeded(split, n, r["origin"], r["item_text"])
                if rng.random() >= KEEP_STORE:
                    continue
                if rng.random() < NOISE:
                    store = misread(store, rng)
                    stats["train_misread"] += 1
            else:  # One reading per receipt.
                store = misread(store, seeded(0, r["origin"].split("#")[0]))
            r["text"] = model_text(r["item_text"], store, segment)
            stats[f"{split}_store_in_text"] += "[SEP]" in r["text"]
        jsonl(args.out / f"{split}.jsonl", rows)
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources=dict(Counter(r["source"] for r in rows)),
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    manifest["store_input"] = dict(keep_store=KEEP_STORE, misread=NOISE, **stats)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")
    print(manifest["store_input"])


if __name__ == "__main__":
    main()
