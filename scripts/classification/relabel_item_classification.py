"""Rebuild the two v1 splits against guideline v1.1, preserving existing assignments."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

import pyarrow.compute as pc
import pyarrow as pa
import pyarrow.parquet as pq

from build_item_classification import digest, jsonl, key, record


BASE = Path("data/classification")
OUT = Path("data/classification_v1_1")
OFF = Path("../openfoodfacts")
WILD = Path("../wildreceipt/wildreceipt")
SPLITS = ("train", "validation")
CAP = 100  # Per new catalog beverage subtype, alongside the existing juice/water data.
SUBTYPES = {
    "soda": ({"en:sodas", "en:colas", "en:lemon-lime-soft-drinks", "en:ginger-ales",
              "en:root-beers"}, r"\b(?:cola|coke|pepsi|sprite|fanta|soda|ginger ale|root beer)\b"),
    "alcohol": ({"en:beers", "en:wines", "en:whiskies", "en:vodkas", "en:rums", "en:gins",
                 "en:tequilas"}, r"\b(?:beer|lager|stout|pale ale|pilsner|ipa|wine|merlot|chardonnay|"
                 r"cabernet|sauvignon|pinot|whisk[e]?y|vodka|tequila|rum|gin)\b"),
}
EXCLUDE = re.compile(r"vinegar|cooking|sauce|mix\b|powder|syrup|concentrate|bak(?:ing|ed)|"
                     r"cake|candy|gumm|biscuit|chocolate|cheese|shampoo|marinad|mustard|"
                     r"non.alcohol|dealcoholi[sz]ed|alcohol.free|sans alcool|0[.,]0\s*%|seasoning|extract|"
                     r"flavou?ring|beef|sausage|chips|malt beverage base", re.I)
RECEIPT_BEVERAGES = {
    "soda": """SmallSoda|FountainSoda|FountainSodaCoke-|FountainSodaSprit|Soda/CokeZero|
        Soda-Medium|LRGSoda|LargeSoda(@2.95)|SMSODA|SODA|SODAFOUNTAIN|SODA--Coke|
        SODAFTN|LimeSoda|FreshLimeSoda(S|HONEYLEMONSODA|SodaPOP!-Kid|DRPEPPER|
        FANTA|FantaOrange|Fantacitron33cl|SPRITE|Sprite-Can|Sprite330ml|SpriteIcon330ml|
        LRGSprite|1MSprite|2Sprite|330mlSpriteZ|POP.,SPRITE|CocaCola|COCACOLAZERO|
        COCA-COLALIGHT(CAN)I@25|COCACOLA1.25LTR049000055375|COCACOLA1.50L|COCACOLANRB|
        CocaCola0,331|CocaColaBottle|CocaColaZeroBot|Coke|CokeDiet|CokeDietCan|
        CokeNormal|COKEZERO|DietCoke|D.COKE|LrgDietCoke|MediumCokeLight|MedCoke|MCoke|
        XLgCoke|LgCoke|LRGCoke|LCoke|REGULARCOKE|*BtCoke|*BtDietCoke|200mlCoke|
        ..MEXICANCOKE|DietCoke(2@3.00)|DIETCOKE(2@2.75)|PEPSI|DietPepsi|MDPEPSI|
        PEPSIBOTTLE#|Pepsi50cl|PepsiCola|PEPSI.M.6X33|BarGingerAle|GlngerAle|
        BOYLANSRootBeer|LargeRootbeer|RootBeer|GingerBeer""",
    "alcohol": """9ozChardonnay|Chardonnay|CraggyRangeChardonnayGls|DuckhornChardonnay9OZ|
        HouseChardonnay|LaBauneChardonnay|HOUSECABERNET(2@7.00)|BVCABERNET|GLPINOTGRIGIO|
        GLSPiuGrigioPinotGrigio|GlsPINOTNOIR|GlsPinotNoirLaetitiaLimite|PINOTGRIGIOJERMANN|
        HOUSEWINE|HouseWhiteWinebyGlass|ParadiseWhiteWine|SoierMerlotBtl|TrefethenEst.Merlot|
        WellVodka|NellVodka|BUDLIGHT|PintBudLight|BudLight22|HEINEKEN|Heineken25cl|
        HeinekenBottle|PintHeineken|LionStout|PalmAle|RealAle|DraftBeer|<<MEDDraftBeer|
        SexyFishLager|TESCOLAGER|HOBGOBLINRUBYBEER|LEFFEBEER|Stoutbeer0.580L|HHLager""",
}


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def catalog_candidates(wanted):
    """Retrieve original tag evidence for every old SKU and sample new eligible SKUs."""
    evidence, pools = {}, defaultdict(dict)
    matchers = {k: re.compile(v[1], re.I) for k, v in SUBTYPES.items()}
    tags = {t for v in SUBTYPES.values() for t in v[0]}
    for part in ("food", "beauty"):
        file = pq.ParquetFile(OFF / f"{part}.parquet")
        codes = pa.array([o.split(":")[1] for o in wanted if o.startswith(part + ":")])
        for batch in file.iter_batches(batch_size=8192, columns=["code","categories_tags","product_name","lang"]):
            old = batch.filter(pc.is_in(batch.column(0), value_set=codes))
            for row in old.to_pylist():
                evidence[f"{part}:{row['code']}"] = set(row["categories_tags"] or [])
            if part != "food":
                continue
            lists = batch.column(1)
            matches = pc.is_in(pc.list_flatten(lists), value_set=pa.array(sorted(tags)))
            idx = pc.unique(pc.filter(pc.list_parent_indices(lists), matches))
            for row in batch.take(idx).to_pylist():
                cat_tags = set(row["categories_tags"] or [])
                if not row["code"] or any(re.search(r"syrup|sauce|vinegar|powder|cooking|non-alcoholic-beers|alcohol-free-beers",t) for t in cat_tags):
                    continue
                names = {e["lang"]: (e["text"] or "").strip() for e in row["product_name"] or []}
                item = names.get("en") or (names.get("main") if row["lang"] == "en" else "")
                if (not item or len(item)>140 or EXCLUDE.search(item)
                        or re.search(r"shao\s*(?:xing|hsing)|^beer bottle$", item,re.I)):
                    continue
                hits = [s for s,(valid,_) in SUBTYPES.items() if valid & cat_tags and matchers[s].search(item)]
                if len(hits) != 1:
                    continue
                sub = hits[0]
                if sub == "alcohol" and re.search(r"ginger beer|root beer|birch beer|butter beer", item,re.I):
                    continue
                origin = f"food:{row['code']}"
                r = record("openfoodfacts", item, "", f"off:{row['code']}", "C08",
                           ",".join(sorted(SUBTYPES[sub][0] & cat_tags)), origin)
                pools[sub].setdefault(key(item), r)
    assert evidence.keys() == wanted, "Missing original catalog entries"
    return evidence, pools


def main():
    OUT.mkdir(exist_ok=True)
    rules = json.loads(Path(__file__).with_name("classification_rules.json").read_text(encoding="utf8"))
    tagmap = {f"en:{t}": c for c,s in rules.items() for t in s["tags"]}
    dictionary = {key(t): c for c,s in rules.items() for t in
                  (s["items"]+"|"+s.get("more_items","")).split("|") if t}
    previous = {s: read(BASE / f"{s}.jsonl") for s in SPLITS}
    oldrows = [r for split in previous.values() for r in split]
    wanted = {r["origin"] for r in oldrows if r["source"]=="openfoodfacts"}
    evidence, pools = catalog_candidates(wanted)
    wild = {r["file_name"]:r for r in read(WILD/"train.txt")}
    oldgroups = {r["group"]:s for s in SPLITS for r in previous[s]}
    used = {key(r["item_text"]) for r in oldrows}
    used_origins = {r["origin"] for r in oldrows}
    out = {s:[] for s in SPLITS}
    ledger, held = [], []
    audit = {a["item"]:a for a in read(Path("results/distilbert_items_v1/train_label_review.jsonl"))}
    extra = {
        "blackcurrant juice syrup": ("outside","Concentrated drink syrup"),
        "organic carrot juice": ("outside","Pure vegetable juice"),
        "real tomato juice 1 ltr": ("outside","Pure vegetable juice"),
        "raw pressery 250ml pet sugarcane juice": ("outside","Sugarcane juice is not fruit juice, water, soda or alcohol"),
        "sun quemch 50% hi juice apple": ("review","Confirm whether sold ready to drink or as squash to dilute"),
        "green cold pressed juice": ("review","Kale and spinach are listed first; fruit dominance unverified"),
        "priya lime pickle in lime juice": ("C09","Lime pickle condiment"),
        "setsoup": ("review","Potential component of a set menu"),
        "sashimidinner": ("review","Standalone fish dish or complete dinner unclear"),
    }
    for t in ["Orange Juice Beverage","Passionate Peach Citrus Fruit Juice Beverage",
              "Hydro Blackcurrant Spring Water Drink","Mixed Veggie & Mixed Fruit Juice",
              "Carrot Fruit Juice","Mixed green juice - Unif - Unif - Unif",
              "Mixed Beetroot, Orange, Apple, Ginger and Lemon blended Juice (Veggie Beet)"]:
        extra[t.lower()] = ("review","Insufficient evidence for fruit dominance or soda")
    for split, rows in previous.items():
        for orig in rows:
            r = dict(orig)
            name = r["item_text"]
            if r["source"]=="openfoodfacts":
                hits = {tagmap[t] for t in evidence[r["origin"]] if t in tagmap}
                cat = next(iter(hits)) if len(hits)==1 else "review"
                why = "Original category tags and matched item type"
            else:
                img, ix = r["origin"].split("#")
                a = wild[img]["annotations"][int(ix)]
                assert a["label"]==11 and a["text"].strip()==name
                cat,why = dictionary[key(name)],"Original product region and receipt dictionary"
            if name in audit:
                a = audit[name]
                cat = {"建议改标":a["candidate"],"建议移出训练":"outside",
                       "保留标签，复核输入文本":"input_repair"}.get(a["status"],"review")
                why = a["evidence"]
            if name.lower() in extra:
                cat,why = extra[name.lower()]
            if cat in ("outside","review","input_repair"):
                held.append(dict(r,original_split=split,status=cat,reason=why))
                action = cat
            else:
                r.update(category_id=cat,label=int(cat[1:])-1)
                action = "retain" if cat==orig["category_id"] else "relabel"
                if action=="relabel":
                    r["evidence"]=why
                out[split].append(r)
            ledger.append(dict(split=split,origin=r["origin"],item=name,old=orig["category_id"],
                               new=cat if cat.startswith("C") else None,action=action,reason=why))
    def add(r, sub):
        name = key(r["item_text"])
        if name in used or r["origin"] in used_origins:
            return False
        used.add(name)
        used_origins.add(r["origin"])
        split = oldgroups.setdefault(r["group"], "validation" if int(digest(r["group"])[:8],16)%100<15 else "train")
        r["beverage_subtype"]=sub
        out[split].append(r)
        ledger.append(dict(split=split,origin=r["origin"],item=r["item_text"],old=None,new="C08",
                           action="add",reason=r["evidence"],subtype=sub))
        return True
    terms = {key(t.strip()):sub for sub,terms in RECEIPT_BEVERAGES.items() for t in terms.split("|")}
    blocked = {hashlib.sha256((WILD/r["file_name"]).read_bytes()).hexdigest() for r in read(WILD/"test.txt")}
    remaining=[]
    for r in read(BASE/"wildreceipt_review.jsonl"):
        name=key(r["item_text"])
        if name not in terms:
            remaining.append(r)
            continue
        img, ix=r["origin"].split("#")
        assert wild[img]["annotations"][int(ix)]["text"].strip()==r["item_text"]
        group=hashlib.sha256((WILD/img).read_bytes()).hexdigest()
        assert group not in blocked
        add(record("wildreceipt",r["item_text"],r["store"],group,"C08",
                   "Reviewed receipt beverage name",r["origin"]),terms[name])
    for sub,pool in pools.items():
        count = 0
        for name in sorted(pool,key=digest):
            count += add(pool[name],sub)
            if count == CAP:
                break
        assert count == CAP
    for field in ("group","item_text","origin"):
        a,b = [{key(r[field]) for r in out[s]} for s in SPLITS]
        assert not a & b,field
    labels = json.loads((BASE/"manifest.json").read_text(encoding="utf8"))["labels"]
    labels["7"]["name"]="Juice, drinking water, soda and alcohol"
    stats={}
    for s,rows in out.items():
        assert not blocked & {r["group"] for r in rows if r["source"]=="wildreceipt"}
        assert len({key(r["item_text"]) for r in rows})==len(rows)
        assert {r["category_id"] for r in rows}==set(rules)
        assert all(r["category_id"]==labels[str(r["label"])]["category_id"] for r in rows)
        assert {r.get("beverage_subtype") for r in rows} >= {"soda","alcohol"}
        # Avoid giving sequential readers a block of only new C08 examples.
        rows.sort(key=lambda r:digest(r["origin"]))
        jsonl(OUT/f"{s}.jsonl",rows)
        stats[s]=dict(size=len(rows),actions=dict(Counter(x["action"] for x in ledger if x["split"]==s)),
                      classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
                      sources=dict(Counter(r["source"] for r in rows)),
                      new_beverages=dict(Counter(r["beverage_subtype"] for r in rows if "beverage_subtype" in r)))
    jsonl(OUT/"decisions.jsonl",ledger)
    jsonl(OUT/"withheld.jsonl",held)
    jsonl(OUT/"remaining_wildreceipt_review.jsonl",remaining)
    report=dict(guidelines="v1.1",labels=labels,splits=stats,remaining_wildreceipt_regions=len(remaining),
                new_catalog_cap_per_subtype=CAP,original_splits_preserved=True,
                off_revision=json.loads((BASE/"manifest.json").read_text(encoding="utf8"))["off_revision"])
    (OUT/"manifest.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
    print(stats)


if __name__=="__main__":
    main()
