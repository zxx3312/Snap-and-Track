"""Add chain-store names from the OpenStreetMap Name Suggestion Index to the store keywords.

Restaurants and fast food count as restaurants; grocery, convenience, department, variety,
wholesale, and drug stores as shops. Cafes and ice-cream parlours are left out, since they
sell mostly drinks and sweets. The whole list is used, worldwide; no name is picked by hand
and the receipt test set is not read. Learned keywords take precedence.

Files: data/brands/<key>/<value>.json of github.com/osmlab/name-suggestion-index (BSD-3),
saved as <key>_<value>.json. Run from the repository root.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import unicodedata

from postprocess_items import WORD_COUNTS, words

TYPES = {
    "restaurant": ["amenity_restaurant", "amenity_fast_food"],
    "shop": ["shop_supermarket", "shop_convenience", "shop_department_store", "shop_variety_store",
             "shop_wholesale", "shop_chemist", "amenity_pharmacy"],
}
NAME_TAGS = ("name", "brand", "name:en", "brand:en")


def latin(name):
    """Accents removed; names in other scripts give None."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).replace("’", "'")
    return plain if plain.isascii() else None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nsi", type=Path, default=Path("data/external/nsi"))
    p.add_argument("--learned", type=Path, default=Path("data/store_types/store_keywords_learned.json"))
    p.add_argument("--out", type=Path, default=Path("data/store_types/store_keywords_chains.json"))
    p.add_argument("--max-count", type=int, default=20,
                   help="A single word seen more often than this in product names is too common to name a store.")
    p.add_argument("--min-lead", type=int, default=6, help="Shortest first word that may stand for the full name.")
    args = p.parse_args()
    counts = Counter(json.loads(WORD_COUNTS.read_text(encoding="utf8")))
    learned = json.loads(args.learned.read_text(encoding="utf8"))["keywords"]
    names, leads = defaultdict(set), defaultdict(set)
    for kind, files in TYPES.items():
        for file in files:
            for item in json.loads((args.nsi / f"{file}.json").read_text(encoding="utf8"))["items"]:
                for name in {item["tags"].get(t) for t in NAME_TAGS} - {None}:
                    w = words(latin(name) or "")
                    if w:
                        names[" ".join(w)].add(kind)
                        # "Yangguofu Spicy Hot Pot" is printed "Yangguofu Malatang": a first word that
                        # is no ordinary word identifies the chain.
                        if len(w) > 1 and len(w[0]) >= args.min_lead and w[0].isalpha() and not counts[w[0]]:
                            leads[w[0]].add(kind)
    keywords, dropped = {}, Counter()
    for source, table in (("chain", names), ("chain_first_word", leads)):
        for name, kinds in sorted(table.items()):
            if name in learned or name in keywords:
                continue
            if len(kinds) > 1:
                dropped["both types"] += 1
            elif " " not in name and (len(name) < 4 or not name.isalpha() or counts[name] > args.max_count):
                dropped["short or common word"] += 1
            else:
                keywords[name] = dict(type=min(kinds), source=source)
    # A first word is void when the same word alone names a chain of the other type.
    for name in [n for n, v in keywords.items() if v["source"] == "chain_first_word" and names.get(n, {v["type"]}) != {v["type"]}]:
        del keywords[name]
    meta = dict(learned=len(learned), chains=dict(Counter(v["type"] for v in keywords.values())),
                by_source=dict(Counter(v["source"] for v in keywords.values())), dropped=dict(dropped),
                max_count=args.max_count, min_lead=args.min_lead, source="osmlab/name-suggestion-index")
    keywords.update(learned)
    args.out.write_text(json.dumps(dict(meta=meta, keywords=dict(sorted(keywords.items()))), ensure_ascii=False,
                                   indent=1), encoding="utf8")
    print(meta)


if __name__ == "__main__":
    main()
