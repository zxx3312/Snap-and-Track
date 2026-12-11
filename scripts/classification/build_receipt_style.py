"""Derive a receipt-style dataset from a reviewed one.

1. WildReceipt transcriptions carry no spaces. Word boundaries are restored and the
   store prefix is dropped, so training text has the shape of inference text.
2. Each training row gets --variants receipt-style copies (abbreviation, word loss,
   store-brand prefix, barcode digits, OCR noise, line-width cut).

Validation receives the spacing fix only. Requires pyarrow for the first run, which
counts words in Open Food Facts English names and caches them in --out.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
import re

from build_item_classification import jsonl, key


SHORT = {"of", "in", "on", "to", "sm", "md", "lg", "xl", "dbl", "lrg", "med", "bt", "gl", "kg", "pc", "pcs"}
UNITS = r"(?:ml|cl|ltr|oz|lbs?|kg|pk|ct|l|g|x)"
MIN_COUNT = 200       # A catalog word must be this common to count as a known piece.
UNKNOWN = (6., 2.5)   # Cost of an unknown piece: base + per character.
BRANDS = ["GV", "KS", "MM", "SB", "TJ", "HT", "PC", "KRO", "365", "O ORG", "SE", "MKT", "FE", "BH"]
STOP = {"with", "and", "the", "of", "in", "from", "for", "a", "&", "-"}
OCR = {"o": "0", "0": "o", "i": "1", "l": "1", "1": "l", "s": "5", "e": "c", "b": "8",
       "m": "rn", "u": "v", "t": "f", "a": "e"}


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def word_counts(off, cache):
    if cache.exists():
        return Counter(json.loads(cache.read_text(encoding="utf8")))
    import pyarrow.parquet as pq
    counts = Counter()
    file = pq.ParquetFile(off / "food.parquet")
    for batch in file.iter_batches(batch_size=8192, columns=["product_name"]):
        for entries in batch.column(0).to_pylist():
            for e in entries or ():
                if e and e["lang"] == "en" and e["text"]:
                    counts.update(re.findall(r"[a-z]{2,}", e["text"].lower()))
    counts = Counter({w: n for w, n in counts.items() if n >= 20})
    cache.write_text(json.dumps(counts, ensure_ascii=False), encoding="utf8")
    return counts


class Segmenter:
    def __init__(self, counts):
        total = sum(counts.values())
        self.cost = {w: -math.log(n / total) for w, n in counts.items()
                     if n >= MIN_COUNT and (len(w) >= 3 or w in SHORT)}
        self.cost.update({w: 9. for w in SHORT if w not in self.cost})

    def run(self, chunk):
        """Lowest-cost split of one same-case letter run. Unknown runs stay whole."""
        s = chunk.lower()
        best = [(0., 0, True)] + [None] * len(s)  # cost, start of last piece, last piece known
        for end in range(1, len(s) + 1):
            options = []
            for start in range(end):
                piece, prior = s[start:end], best[start]
                if prior[0] == math.inf:
                    continue
                if piece in self.cost:
                    options.append((prior[0] + self.cost[piece], start, True))
                # Unknown pieces must be substantial and never adjacent, or the cut is arbitrary.
                elif (prior[2] and len(piece) >= 4 and end - start < len(s)) or start == 0 and end == len(s):
                    options.append((prior[0] + UNKNOWN[0] + UNKNOWN[1] * len(piece), start, False))
            best[end] = min(options, default=(math.inf, 0, False))
        pieces, end = [], len(s)
        while end:
            start = best[end][1]
            pieces.append(chunk[start:end])
            end = start
        return " ".join(reversed(pieces))

    def __call__(self, text):
        text = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|(?<=[A-Za-z])(?=\d)", " ", text)
        text = re.sub(rf"(?<=\d)(?!{UNITS}(?![A-Za-z]))(?=[A-Za-z])", " ", text, flags=re.I)
        text = re.sub(r"(?<=[A-Za-z])(?=\()|(?<=[,)])(?=[A-Za-z0-9])", " ", text)
        # Capitalized words are already delimited by their case.
        text = re.sub(r"(?<![A-Za-z])(?:[A-Z]{6,}|[a-z]{6,})(?![A-Za-z])", lambda m: self.run(m[0]), text)
        return " ".join(text.split())


def shorten(word, rng):
    """Receipt printers cut words or drop their vowels."""
    if len(word) < 5 or not word.isalpha():
        return word
    if rng.random() < .5:
        return word[:rng.randint(3, 5)]
    return word[0] + re.sub(r"[aeiouAEIOU]", "", word[1:])


def receipt_style(text, catalog, rng):
    words = text.split()
    if catalog:
        kept = [w for w in words if w.lower() not in STOP]
        words = kept or words
        if len(words) > 3:
            dropped = [w for w in words if rng.random() > .15]
            words = dropped if len(dropped) >= 2 else words
    rate = rng.choice((0, .3, .6, .9)) if catalog else rng.choice((0, 0, .3))
    # A lone word is the whole evidence for its class.
    words = [shorten(w, rng) if len(words) > 1 and rng.random() < rate else w for w in words]
    if catalog and rng.random() < .2:
        words.insert(0, rng.choice(BRANDS))
    text = " ".join(words)
    if catalog and rng.random() < .7:
        text = text.upper()
    if rng.random() < .2:
        spots = [i for i, c in enumerate(text) if c.lower() in OCR]
        if spots:
            i = rng.choice(spots)
            new = OCR[text[i].lower()]
            text = text[:i] + (new.upper() if text[i].isupper() else new) + text[i + 1:]
    if rng.random() < .12 and " " in text:
        i = rng.choice([i for i, c in enumerate(text) if c == " "])
        text = text[:i] + text[i + 1:]
    if rng.random() < .3 and len(text) > 14:
        text = text[:rng.randint(14, 22)].rstrip()
    if catalog and rng.random() < .1:
        text += " " + "".join(rng.choice("0123456789") for _ in range(12))
    return text


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=Path("data/classification_v2"))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--off", type=Path, default=Path("../openfoodfacts"))
    p.add_argument("--variants", type=int, default=3, help="Receipt-style copies per training row.")
    p.add_argument("--counts", type=Path, default=None, help="Word-count cache; defaults to --out.")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    segment = Segmenter(word_counts(args.off, args.counts or args.out / "word_counts.json"))
    splits = {}
    for split in ("train", "validation"):
        splits[split] = rows = read(args.base / f"{split}.jsonl")
        for r in rows:
            if r["source"] == "wildreceipt":
                # Rows reviewed by hand may carry their own word boundaries.
                spaced = r.pop("spaced_item_text", None) or segment(r["item_text"])
                r["raw_item_text"], r["item_text"] = r["item_text"], spaced
                assert key(r["raw_item_text"]) == key(r["item_text"])
            r["text"] = r["item_text"]
    taken = {key(r["item_text"]) for rows in splits.values() for r in rows}
    copies = []
    for r in splits["train"]:
        rng = random.Random(int(hashlib.sha256(r["origin"].encode("utf8")).hexdigest(), 16))
        made = 0
        for _ in range(args.variants * 5):
            if made == args.variants:
                break
            text = receipt_style(r["item_text"], r["source"] == "openfoodfacts", rng)
            if len(key(text)) < 3 or key(text) in taken:
                continue
            taken.add(key(text))
            copies.append(dict(r, text=text, item_text=text, base_item_text=r["item_text"], augmented=True))
            made += 1
    splits["train"] += copies
    random.Random(441).shuffle(splits["train"])
    manifest = json.loads((args.base / "manifest.json").read_text(encoding="utf8"))
    manifest.update(parent=str(args.base), receipt_style=dict(
        wildreceipt="word boundaries restored, store prefix dropped",
        variants_per_training_row=args.variants, augmented_rows=len(copies)), splits={})
    for split, rows in splits.items():
        jsonl(args.out / f"{split}.jsonl", rows)
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources=dict(Counter(r["source"] for r in rows)),
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")
    print({s: len(rows) for s, rows in splits.items()}, "augmented", len(copies))


if __name__ == "__main__":
    main()
