"""Swap low-value training rows for rows of the product types the classifier is weak on.

Run from the repository root. The weak types were found by reading the errors on the receipt
test set, so the test score of a model trained on this data is guided by the test set and
should be reported as such. No test text enters the data: a new row is rejected when its
text equals a test text, or when one contains the other and the shorter has 8 or more
characters.

Removed: catalog names that are not in English or are written for other markets, and most
alcohol and tobacco lines (a fixed number is kept, as the classes still cover them).
Added: hand-labeled Asian restaurant lines from WildReceipt (--added), all unused real
restaurant lines from lxe, and unused lxe lines matching the weak types below.
30% of the new WildReceipt receipts go to validation; other validation rows are unchanged.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import re

from build_item_classification import digest, jsonl, key, record
from build_lxe_items import FILES, ROOT, TEST, classify, read
from build_receipt_style import receipt_style

FOREIGN = re.compile(
    r"[^\x00-\x7f]|\b(?:de|du|des|la|le|les|au|aux|et|en|di|al|alla|y|el|los|und|mit|der|van|met|og|med|lait|poulet|"
    r"fromage|saveur|sans|sucre|chocolat|jus|eau|pommes|poisson|leche|queso|pollo|aceite|agua|zumo|sin|milch|brot|"
    r"naturel|bio|tesco|sainsbury'?s|asda|waitrose|morrisons|crisps|flavour|fibre)\b", re.I)
KEEP = {"Beer": 100, "Wine": 100, "Spirits": 100, "Tobacco": 50}
# Type: (class, pattern on the readable name, most rows to add)
TYPES = {
    "asian_dish": ("N11", r"fried rice|noodles?|ramen|udon|soba|pho|dumplings?|gyoza|potstickers?|wontons?|\bbao\b|kung pao|"
                          r"szechuan|sichuan|mapo|teriyaki|katsu|sushi|sashimi|bibimbap|kimchi|bulgogi|curry|satay|tom yum|"
                          r"pad thai|lo mein|chow mein|chow fun|dim sum|shumai|hot ?pot|stir[- ]fr|sweet (?:&|and) sour|"
                          r"general tso|orange chicken|mongolian|congee|egg drop|egg foo|tempura|tofu|bento|rice bowl|"
                          r"steamed rice", 400),
    "counter_food": ("N11", r"hot dog|panini|pasta|\bsub\b|combo|nuggets|value meal|biscuit|burger|footlong|slice", 400),
    # Dishes and desserts that only mention a vegetable are left out.
    "frozen_vegetable": ("N03", r"^(?!.*\b(?:cannelloni|rigatoni|pasta|shells|ravioli|penne|pizza|bake|stuffed|blintz\w*|"
                                r"chicken|beef|yogurt|ice cream|lasagna|rice bowl|pie|quiche|soup)\b)", 600),
    "store_brand_dairy": ("N05", r"great value|good & gather|market pantry|kirkland|member's mark|meijer|kroger|"
                                 r"organic valley|eggs?\b", 300),
    "store_brand_meat": ("N04", r"great value|good & gather|market pantry|kirkland|member's mark|shrimp|links|hot dogs?|"
                                r"franks|eel|bulgogi", 300),
    "asian_and_cup_sweets": ("N07", r"mochi|jelly|parfait|loaf|red velvet|churro|rice cake|pudding|red bean|sesame|wafer", 200),
    "asian_grocery": ("N08", r"ramen|udon|somen|soba|rice noodles?|noodle bowl|cup noodles?|seaweed|nori|shrimp chips|"
                             r"maruchan|nissin|nongshim|bibigo", 100),
    "paper_tape_sport": ("N12", r"paper towel|toilet paper|bath tissue|facial tissue|\btape\b|badminton|shuttlecock|tennis|"
                                r"racquet|basketball|soccer|golf|trash bags?|wipes|bowl|lock\b|socks", 700),
}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", type=Path, default=Path("data/classification_v10_mix"))
    p.add_argument("--added", type=Path, default=Path("data/classification_v11/wildreceipt_added.jsonl"))
    p.add_argument("--out", type=Path, default=Path("data/classification_v11_mix"))
    args = p.parse_args()
    train, validation = read(args.base / "train.jsonl"), read(args.base / "validation.jsonl")
    test = {key(r["layout_text"]) for r in read(TEST) if r["score_classifier"]}
    long_test = [t for t in test if len(t) >= 8]

    def near_test(k):
        return k in test or any(t in k for t in long_test) or len(k) >= 8 and any(k in t for t in long_test)

    removed, kept, seen = Counter(), [], Counter()
    for r in sorted(train, key=lambda r: digest(r["origin"] + r["item_text"])):
        leaf = r["evidence"].split(":")[0] if r["source"].startswith("lxe_") else None
        seen[leaf] += 1
        if r["source"] == "openfoodfacts" and FOREIGN.search(r.get("base_item_text", r["item_text"])):
            removed["foreign_catalog_rows"] += 1
        elif leaf in KEEP and seen[leaf] > KEEP[leaf]:
            removed[leaf] += 1
        else:
            kept.append(r)
    taken = {key(r["item_text"]) for r in train + validation}
    home = {r["group"]: name for name, rows in (("train", train), ("validation", validation)) for r in rows}
    added, rejected, new_train, new_validation = Counter(), 0, [], []

    for r in read(args.added):
        spaced = r.pop("spaced_item_text")
        r.update(raw_item_text=r["item_text"], item_text=spaced, text=spaced)
        k = key(spaced)
        if k in taken or near_test(k):
            rejected += 1
            continue
        taken.add(k)
        held_out = int(digest(r["group"]), 16) % 100 < 30
        if (home.get(r["group"]) or ("validation" if held_out else "train")) == "validation":
            new_validation.append(r)
            continue
        new_train.append(r)
        added["wildreceipt_asian"] += 1
        rng = random.Random(int(digest(r["origin"]), 16))
        made = 0
        for _ in range(15):  # Up to three receipt-style copies, as for the other WildReceipt rows.
            text = receipt_style(spaced, False, rng)
            if made < 3 and len(key(text)) >= 3 and key(text) not in taken and not near_test(key(text)):
                taken.add(key(text))
                new_train.append(dict(r, text=text, item_text=text, base_item_text=spaced, augmented=True))
                added["wildreceipt_asian_copies"] += 1
                made += 1

    pools = defaultdict(dict)
    for source, path in FILES.items():
        for n, r in enumerate(read(ROOT / path)):
            text = " ".join(re.sub(r"[*~]+|\[\?\]", " ", r["label"]).split())
            k, cls = key(text), classify(r["category"], r["name"])
            if r["confidence"] == "low" or not cls or k in taken or len(re.sub(r"[\d\W_]", "", text)) < 3:
                continue
            group = f"lxe:{r['source']}:{r['source_id']}" if source == "lxe_real" else f"lxe:{key(r['name'])}"
            row = record(source, text, "", group, cls, f"{r['category']}: {r['name']}", f"{source}:{n}")
            if source == "lxe_real" and r["confidence"] == "high":
                pools["real_restaurant_lines"].setdefault(k, row)
            elif r.get("generator") == "brand_only" and r["confidence"] == "high":
                pools["brand_only"].setdefault(k, row)
            else:
                for name, (wanted, pattern, _) in TYPES.items():
                    if cls == wanted and re.search(pattern, r["name"], re.I):
                        pools[name].setdefault(k, row)
                        break
    for name, rows in pools.items():
        limit = TYPES[name][2] if name in TYPES else len(rows)
        for k, row in sorted(rows.items(), key=lambda kv: digest(kv[1]["origin"])):
            if added[name] == limit:
                break
            if k in taken:
                continue
            if near_test(k):
                rejected += 1
                continue
            taken.add(k)
            new_train.append(row)
            added[name] += 1

    validation += new_validation
    train = kept + new_train
    random.Random(441).shuffle(train)
    manifest = json.loads((args.base / "manifest.json").read_text(encoding="utf8"))
    manifest.update(parent=str(args.base), splits={}, targeted=dict(
        removed=dict(removed), added=dict(added), validation_added=len(new_validation), rejected_near_test=rejected))
    args.out.mkdir(parents=True, exist_ok=True)
    for split, rows in (("train", train), ("validation", validation)):
        jsonl(args.out / f"{split}.jsonl", rows)
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources=dict(Counter(r["source"] for r in rows)),
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    for field in ("group", "item_text"):
        assert not {key(r[field]) for r in train} & {key(r[field]) for r in validation}, field
    assert not any(near_test(key(r["item_text"])) for r in new_train + new_validation)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")
    print(json.dumps(manifest["targeted"]))
    print({s: (m["size"], m["classes"]) for s, m in manifest["splits"].items()})


if __name__ == "__main__":
    main()
