"""Move part of the reviewed real receipts into training. Run from the repository root.

Pages that share an item text are repeat photos or the same menu, so they are grouped
and a group goes to one side only. Groups rich in Chinese dish names are preferred for
training, plus a hashed share of the rest. The remaining pages stay as the held-out test.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from build_item_classification import digest, jsonl, key, record


RUN = Path("runs/paddle_layout_20261209_202137_053ddb")
CHINESE = re.compile(r"wok|braised|stir.?fried|dry pot|szechuan|sweet & sour|chili|malatang|broth|casserole|"
                     r"napa|twice cooked|stewed|scrambled egg", re.I)
MIN_CHINESE = 5   # A group with this many Chinese dish lines trains.
SHARE = 4         # One in SHARE of the other groups trains.


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def menu_key(text):
    """Item text without a leading menu code such as P03. or E24."""
    return key(re.sub(r"^\s*[A-Za-z]{0,2}\d+\.?\s*", "", text)) or key(text)


def page_groups(items):
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    first = {}
    for r in items:
        root = find(r["page"])
        k = menu_key(r["layout_text"])
        if k in first:
            parent[root] = find(first[k])
        else:
            first[k] = r["page"]
    groups = defaultdict(list)
    for r in items:
        groups[find(r["page"])].append(r)
    return list(groups.values())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=Path("data/classification_v5"))
    p.add_argument("--reference", type=Path, default=RUN / "receipt154_item_reference_v4.jsonl")
    p.add_argument("--out", type=Path, default=Path("data/classification_v6"))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    reference = read(args.reference)
    scored = [r for r in reference if r["score_classifier"]]
    train_pages, report = set(), []
    for rows in page_groups(scored):
        pages = sorted({r["page"] for r in rows})
        chinese = sum(r["gold_label"] == "N11" and bool(CHINESE.search(r["layout_text"])) for r in rows)
        chosen = chinese >= MIN_CHINESE or int(digest(f"pages {pages}"), 16) % SHARE == 0
        if chosen:
            train_pages.update(pages)
        report.append(dict(pages=pages, items=len(rows), chinese_dish_lines=chinese,
                           side="train" if chosen else "held_out"))

    splits = {s: read(args.base / f"{s}.jsonl") for s in ("train", "validation")}
    manifest = json.loads((args.base / "manifest.json").read_text(encoding="utf8"))
    ids = [manifest["labels"][str(i)]["category_id"] for i in range(12)]
    taken = {key(r["item_text"]) for rows in splits.values() for r in rows}
    added = []
    for r in scored:
        text = r["layout_text"]
        # A text already in either split adds nothing and would break their separation.
        if r["page"] not in train_pages or len(key(text)) < 3 or key(text) in taken:
            continue
        taken.add(key(text))
        row = record("receipt154", text, "", f'receipt154:page_{r["page"]:04d}', r["gold_label"],
                     "Manually reviewed label from the 154 real receipt pages", r["item_id"])
        row["label"] = ids.index(r["gold_label"])
        added.append(row)
    splits["train"] += added
    manifest.update(parent=str(args.base), splits={}, receipt_rows=dict(
        reference=str(args.reference), train_pages=sorted(train_pages), added=len(added),
        added_by_class=dict(sorted(Counter(r["category_id"] for r in added).items())), groups=report))
    for split, rows in splits.items():
        rows.sort(key=lambda r: digest(r["origin"]))
        jsonl(args.out / f"{split}.jsonl", rows)
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources=dict(Counter(r["source"] for r in rows)),
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")

    # The held-out reference scores only pages that stayed out of training.
    for r in reference:
        r["used_for_training"] = r["page"] in train_pages
        r["score_classifier"] = r["score_classifier"] and not r["used_for_training"]
    jsonl(args.reference.with_name(args.reference.stem + "_heldout.jsonl"), reference)
    held = [r for r in reference if r["score_classifier"]]
    print(f"train pages {len(train_pages)}, receipt items in those pages "
          f"{sum(r['page'] in train_pages for r in scored)}, new training rows {len(added)}")
    print("held-out items", len(held), dict(sorted(Counter(r["gold_label"] for r in held).items())))


if __name__ == "__main__":
    main()
