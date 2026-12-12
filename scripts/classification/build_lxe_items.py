"""Build training rows from the two lxe receipt datasets. Run from the repository root.

Sources, downloaded to data/external/lxe/ (see each folder's README for licenses):
  taxonomy/  lxe/receipt-line-items-taxonomy     MIT    real and synthetic printed lines
  odbl/      lxe/receipt-household-lines-odbl    ODbL   synthetic lines from Open Food Facts products

Every source row pairs a printed line ("GV PPR TWL 6RL") with a readable name ("Great Value
Paper Towels") and one of 39 categories, all assigned by an LLM. The printed line becomes the
training text. The category gives the N01-N12 class directly where it can; mixed categories
(Produce, Frozen, Pantry, ...) are split by the rightmost known product noun of the readable
name, so "Pasta Sauce" follows "sauce". Products outside the v4 scheme, and names without a
known noun, are dropped.

Printed lines equal to a receipt-test, supermarket-dev or validation text are removed, as are
lines that carry conflicting classes. Rows are then sampled evenly over the source categories
of each class up to --per-class. Validation is the v5 validation split, unchanged.

--with-base also keeps the training rows of that dataset (for example data/classification_v5_aug).
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import re

from build_item_classification import digest, jsonl, key, record

ROOT = Path("data/external/lxe")
FILES = {"lxe_real": "taxonomy/real_lines.jsonl", "lxe_synth": "taxonomy/synthetic_lines.jsonl",
         "lxe_household": "taxonomy/household_synth.jsonl", "lxe_catalog": "odbl/household_catalog.jsonl",
         "lxe_off": "odbl/synthetic_off_lines.jsonl"}
TEST = Path("runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v4.jsonl")
DEV = Path("data/classification_v7/wildreceipt_added.jsonl")

WHOLE = {"Meals": "N11", "Desserts": "N07", "Restaurant Drinks": "N09", "Soda, Juice & Water": "N09",
         "Coffee & Tea": "N09", "Beer": "N09", "Wine": "N09", "Spirits": "N09", "Meat & Seafood": "N04",
         "Dairy & Eggs": "N05"}
WHOLE.update(dict.fromkeys((
    "Cleaning & Laundry", "Paper & Disposables", "Kitchen & Home", "Medicine & Pharmacy", "Vitamins & Supplements",
    "Personal Care & Beauty", "Clothing & Shoes", "Electronics", "Home & Garden", "Tools & Auto",
    "Toys, Games & Books", "Office & School", "Pet Supplies", "Baby & Kids", "Tobacco"), "N12"))
# Never a product of the scheme: Baby Food, Gift Cards, Fuel, Parking, Entertainment, Fees, Other.

FRUIT = ("apples? pears? oranges? grapes? limes? lemons? peach(?:es)? nectarines? plums? pluots? mango(?:e?s)? melons? "
         "watermelons? cantaloupes? honeydews? grapefruits? bananas? plantains? kiwis? kiwifruit cherry cherries "
         "\\w*berry \\w*berries avocados? pineapples? papayas? guavas? mandarins? clementines? tangerines? pomegranates? "
         "figs? persimmons? lychees? longans? rambutans? mangosteens? calamansi pomelos? apricots? fruit")
VEG = ("potato(?:es)? lettuce mushrooms? onions? squash tomato(?:es)? peppers? carrots? spinach root cabbage sprouts choy "
       "peas greens eggplants? kale beans cucumbers? broccoli lemongrass florets arugula radish(?:es)? chives basil "
       "parsley zucchini cauliflower shallots? pumpkins? tarragon romaine artichokes? oregano asparagus dill jicama leeks? "
       "endive celery beets? malanga rosemary rutabagas? parsnips? garlic nopales chard yams? corn turnips? microgreens "
       "sage chayotes? cilantro mint thyme scallions? ginger okra cassava yuca taro bok fennel watercress jalapenos? "
       "collards? vegetables? veggies edamame")
NOUNS = {
    "Produce": {
        "N01": FRUIT, "N02": VEG + " salad spring~mix bitter~melon winter~melon",
        None: "kits? juice dried dates coconuts? cane nuts? sugar tamarind"},
    "Frozen": {
        "N03": VEG, "N04": "",
        "N07": "ice~cream gelato sherbet sorbet(?:to)? cones? popsicles? pops fro(?:zen|~)?~?yogurt dessert cheesecake "
               "cakes? pies? fudge cream~bars? cream~sandwich(?:es)?",
        "N11": "pizza pizzas meals? entrees? dinner lasagna burritos? sandwich(?:es)? pot~pies? dumplings potstickers "
               "pierogies ravioli pasta bowls? rice cheeseburgers? waffles? pancakes? egg~rolls? spring~rolls? taquitos "
               "quesadillas? alfredo mac(?:aroni)? soup enchiladas? corn~dogs? fried~rice noodles",
        None: FRUIT + " topping fries tots browns nuggets tenders patties burgers? toast bread sticks rings meatballs "
                      "chicken beef sausage bacon shrimp fillets fish bars? concentrate dough rolls cheese bites"},
    "Pantry": {
        "N06": "rice flour quinoa couscous oats grits cornmeal barley tortillas farro bulgur",
        "N07": "pudding gelatin jell~?o",
        "N08": "beans soups? pasta spaghetti rotini penne linguine fettuccine noodles? ramen macaroni shells tuna sardines "
               "salmon chili corn peas tomato(?:es)? carrots beets vegetables mushrooms spinach ravioli tortellini gnocchi "
               "chowder bisque stew chips crackers lentils spam potatoes artichokes asparagus hominy "
               "mac~&~cheese macaroni~&~cheese",
        "N10": "sauce dressing oil seasoning mustard ketchup vinegar mayonnaise mayo marinade vinaigrette paste gravy salt "
               "pepper rub relish pesto sriracha spices? cinnamon paprika cumin oregano turmeric honey syrup butter "
               "peanut~butter spread teriyaki garlic~powder onion~powder chili~powder curry~powder cooking~spray "
               "taco~seasoning salsa extract",
        None: "mix broth stock sugar sweetener olives pickles frosting icing sprinkles topping soda baking~powder creamer "
              "juice water applesauce filling milk snacks? cocktail crumbs powder cubes starch yeast ready~rice "
              "minute~rice capers sauerkraut puree " + FRUIT},
    "Breakfast & Cereal": {
        "N06": "cereal granola oatmeal oats cheerios flakes muesli grits crunch chex bran wheat krispies puffs farina",
        "N10": "peanut~butter almond~butter nut~butter cashew~butter butter syrup preserves? honey spread jelly jam "
               "marmalade molasses nutella agave",
        None: "bars? pastries mix powder squares waffles? pancakes? donuts biscuits cookies"},
    "Snacks & Candy": {
        "N04": "jerky",
        "N07": "cookies? candy candies chocolates? gum mints? marshmallows? bears worms wafers? gumm(?:y|ies) truffles? "
               "licorice lollipops? caramels? taffy fudge macaroons? biscotti biscuits? cakes? brownies? kisses m&ms? "
               "snickers reese's twix skittles starburst oreos? chews chocolate~bars? candy~bars? chocolate~chips?",
        "N08": "chips crackers? peanuts? almonds? popcorn cashews? pretzels? nuts crisps walnuts pecans pistachios pepitas "
               "rinds trail~mix snack~mix saltines doritos cheetos fritos lays pringles tostitos ritz puffs curls "
               "macadamias sunflower~seeds pumpkin~seeds",
        None: "bars? raisins applesauce squeeze dates prunes dried fruit~snacks sauce seeds mix"},
    "Bakery & Bread": {
        "N06": "breads? rolls? buns? bagels? tortillas? croissants? toast baguettes? loaf ciabatta naan focaccia breadsticks "
               "challah flatbreads? brioche pita english~muffins? sourdough wraps",
        "N07": "cakes? muffins? pies? donuts? doughnuts? cookies? cheesecakes? cupcakes? brownies? pastry pastries danish "
               "eclairs? macarons? cannoli tarts? cinnamon~rolls? sweet~rolls? tiramisu mooncakes?",
        None: "dough crusts? croutons icing mix filling scones? biscuits? pizza crumbs tray"},
    "Deli & Prepared": {
        "N04": "ham salami turkey breast pepperoni bologna pastrami prosciutto roast~beef mortadella salame lunch~meat "
               "lunchmeat sausage capicola bacon",
        "N05": "cheese provolone muenster swiss cheddar gouda havarti tofu",
        "N10": "salsa dips? hummus hommus guacamole dressing pico~de~gallo salsa~fresca",
        "N11": "salad coleslaw slaw sandwich(?:es)? sub hoagie wraps? soup sushi rice bowl lasagna combo platter tamales? "
               "burritos? pizza wings tenders chowder meal dinner meatloaf potatoes empanadas? dumplings pasta quiche stew "
               "enchiladas? rotisserie~chicken fried~chicken mac(?:aroni)?~(?:&|and)~cheese california~roll spring~rolls? "
               "egg~rolls? siu~mai quesadillas?",
        None: "chicken beef pork tray eggs bar sauce spread fruit dog buns"},
}
COMPILED = {leaf: [(cls, re.compile(r"\b(?:" + w.replace("~", r"\s?") + r")(?!\w)")) for cls, spec in groups.items()
                   for w in spec.split()] for leaf, groups in NOUNS.items()}
NOT_MEAT = re.compile(r"\b(?:seitan|tempeh|plant|vegan|veggie|vegetarian|impossible|beyond|meatless|broth|stock)\b")
NOT_DAIRY = re.compile(r"\b(?:almond|oat|soy|coconut|cashew|rice|hemp|banana|flax|macadamia|pea)\s?-?milk|"
                       r"\b(?:silk|creamer|alternative|vegan|plant|non-?dairy|dairy[- ]free|shortening|topping|lard|dip)\b")
NOT_DRINK = re.compile(r"\b(?:creamers?|coffee-?mate|syrup|filters?|cocoa|marshmallows?|sweetener|protein|supplement)\b")
DRINK_MILK = re.compile(r"^(?:\w+%? )?(?:chocolate |whole |skim |2% |1% )?milk$")
PLAIN_SIDE = re.compile(r"^(?:extra |add |side |side of )?(?:" + "|".join((FRUIT + " " + VEG).split())
                        + r"|cheese|butter|milk|eggs?|bread|toast|sauce|dressing|ketchup|bacon|rice)$")


def classify(leaf, name):
    """N01-N12 class of one source row, or None when it falls outside the scheme."""
    name = " ".join(re.sub(r"\s+", " ", name.casefold()).split())
    if leaf in COMPILED:
        # "Tuna in Vegetable Oil" is tuna: modifiers after a preposition do not name the product.
        head = re.split(r"\s(?:in|with|w/|for)\s", name)[0]
        found = [(m.end(), m.end() - m.start(), cls) for cls, p in COMPILED[leaf] for m in p.finditer(head)]
        if not found:
            return None
        cls = max(found, key=lambda f: f[:2])[2]
        if leaf == "Snacks & Candy" and cls == "N08" and re.search(r"\b(?:chocolate|yogurt)\b", head):
            return "N07"
        return cls
    cls = WHOLE.get(leaf)
    if leaf == "Meat & Seafood":
        return "N05" if re.search(r"\btofu\b", name) else None if NOT_MEAT.search(name) else cls
    if leaf == "Dairy & Eggs":
        if re.search(r"\bmargarine\b", name):
            return "N10"
        return None if NOT_DAIRY.search(name) or re.search(r"\bspread$", name) and "cheese" not in name else cls
    if cls == "N09":
        return None if NOT_DRINK.search(name) else "N05" if DRINK_MILK.search(name) else cls
    if leaf == "Meals":
        return None if PLAIN_SIDE.search(name) else cls
    if leaf == "Desserts":
        return None if re.search(r"\b(?:croissants?|bread|bagels?|toast|raisins?)$", name) else cls
    if leaf == "Vitamins & Supplements":
        return None if re.search(r"\b(?:protein|shake|drink|bars?|powder|tea)\b", name) else cls
    return cls


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--validation", type=Path, default=Path("data/classification_v5_aug"),
                   help="Dataset whose validation split and label names are used.")
    p.add_argument("--with-base", type=Path, default=None, help="Also keep the training rows of this dataset.")
    p.add_argument("--confidence", nargs="+", default=["high"], choices=["high", "medium", "low"])
    p.add_argument("--per-class", type=int, default=2500)
    args = p.parse_args()
    validation = read(args.validation / "validation.jsonl")
    blocked = {key(r["layout_text"]) for r in read(TEST)} | {key(r["item_text"]) for r in read(DEV)}
    blocked |= {key(r["item_text"]) for r in validation}
    stats, votes, first = Counter(), defaultdict(Counter), {}
    for source, path in FILES.items():
        for n, r in enumerate(read(ROOT / path)):
            stats["source_rows"] += 1
            if r["confidence"] not in args.confidence:
                stats["dropped_confidence"] += 1
                continue
            cls = classify(r["category"], r["name"])
            if cls is None:
                stats["dropped_outside_scheme"] += 1
                continue
            text = " ".join(re.sub(r"[*~]+|\[\?\]", " ", r["label"]).split())
            k = key(text)
            if len(re.sub(r"[\d\W_]", "", text)) < 3:
                stats["dropped_no_words"] += 1
                continue
            if k in blocked or key(r["name"]) in blocked and source == "lxe_off":
                stats["dropped_evaluation_text"] += 1
                continue
            votes[k][cls] += 1
            first.setdefault((k, cls), (source, n, text, r))
    pools = defaultdict(lambda: defaultdict(list))
    for k, count in votes.items():
        (cls, top), total = count.most_common(1)[0], sum(count.values())
        if top / total < .75:
            stats["dropped_conflicting_texts"] += 1
            continue
        source, n, text, r = first[k, cls]
        group = f"lxe:{r['source']}:{r['source_id']}" if source == "lxe_real" else f"lxe:{key(r['name'])}"
        row = record(source, text, "", group, cls, f"{r['category']}: {r['name']}", f"{source}:{n}")
        # Real printed lines are scarce, so they form their own pool and are used first.
        pools[cls]["real" if source == "lxe_real" else r["category"]].append(row)
    stats["usable_texts"] = sum(len(rows) for leafs in pools.values() for rows in leafs.values())
    print("usable per class", {c: sum(map(len, v.values())) for c, v in sorted(pools.items())})
    chosen = []
    for cls, leafs in sorted(pools.items()):
        for rows in leafs.values():
            rows.sort(key=lambda r: digest(r["origin"]))
        left = args.per_class
        take = leafs.pop("real", [])[:left // 2]
        left -= len(take)
        # Equal shares per source category; small categories pass their unused share on.
        for i, rows in enumerate(sorted(leafs.values(), key=len)):
            share = min(len(rows), left // (len(leafs) - i))
            take, left = take + rows[:share], left - share
        chosen += take
    train = list(chosen)
    if args.with_base:
        base = read(args.with_base / "train.jsonl")
        have = {key(r["item_text"]) for r in base}
        train = base + [r for r in chosen if key(r["item_text"]) not in have]
    random.Random(441).shuffle(train)
    manifest = json.loads((args.validation / "manifest.json").read_text(encoding="utf8"))
    manifest.update(parent=str(args.with_base), splits={}, lxe=dict(
        confidence=args.confidence, per_class=args.per_class, **stats,
        lxe_rows=sum(r["source"].startswith("lxe_") for r in train),
        categories={c: dict(Counter(r["evidence"].split(":")[0] for r in chosen if r["category_id"] == c).most_common())
                    for c in sorted(pools)}))
    args.out.mkdir(parents=True, exist_ok=True)
    for split, rows in (("train", train), ("validation", validation)):
        jsonl(args.out / f"{split}.jsonl", rows)
        manifest["splits"][split] = dict(
            size=len(rows), classes=dict(sorted(Counter(r["category_id"] for r in rows).items())),
            sources=dict(Counter(r["source"] for r in rows)),
            sha256=hashlib.sha256((args.out / f"{split}.jsonl").read_bytes()).hexdigest())
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")
    print(json.dumps(dict(stats)))
    print("train", manifest["splits"]["train"])


if __name__ == "__main__":
    main()
