# v7 additional data: WildReceipt supermarket items

`wildreceipt_added.jsonl` holds 572 item lines labeled one by one from WildReceipt receipts of supermarkets, drugstores and general stores (labeled by an AI assistant, without a full human review). These rows are now used in `data/classification_v10`, merged by `scripts/classification/add_wildreceipt_items.py`.

## Source

- English receipts were selected by store name: Walmart, Target, Costco, Sam's Club, Aldi, Kroger / King Soopers, Safeway, Albertsons, Publix, Meijer, H-E-B, Food Lion, Hannaford, Giant Eagle, ShopRite, Whole Foods, Trader Joe's, CVS, Walgreens, Rite Aid, Dollar Tree, Circle K, 7-Eleven, Tesco, Morrisons, Waitrose, Sainsbury's, ASDA, Co-op, Coles, Aldi Australia, and a few independent grocery stores.
- Both the train and test parts of WildReceipt are used. Duplicate photos were removed by image hash, and receipts with a tip line were skipped.
- Lines whose normalized text was already in v5 were skipped (709 lines), and only one copy of repeated lines among the new candidates was kept.
- 841 candidates were reviewed in total: 572 were kept and 269 rejected.

## Rejected lines

- Fees, deposits, coupons, payment lines and department codes, such as `DEPOSITFEE`, `MASTERCARD`, `-GrA`.
- Abbreviations where the product could not be identified, such as `GRMN6PK`, `TOTAL03`, `CCOMINIBF`.
- Products not covered by the N01–N12 scheme and with no precedent in the training set: frozen or dried fruit, plant milk, olives and pickles, sugar, baking soda and baking powder, coffee beans and tea bags, cereal bars and protein bars, dried beans, broth and soup, and powdered drinks.
- Items whose category depends on how they are stored, when that could not be determined, such as `PETITSPOIS`, `FISHFINGERS`, `GVFRIES`.
- One restaurant and one bicycle co-op that matched a store name by mistake.

## How borderline items were classified

| Item type | Category | Reason |
| --- | --- | --- |
| Canned fish, canned meat, canned beans and vegetables | N08 | The scheme treats canned goods as packaged shelf food |
| Plain or roasted nuts, trail mix, popcorn | N08 | Packaged savory snacks |
| Hummus, salsa, dips, nut butter, jam, margarine, lard | N10 | Spreads, sauces and fats |
| Tortillas, wraps, bagels, potato cakes | N06 | Bread products |
| Frozen waffles, frozen pizza, frozen mac and cheese, frozen dumplings, ready rice | N11 | Same as the test set (`GVHOMESTYLE` waffles are labeled N11), and consistent with the v4 scheme |
| Boxed dinner kits (Hamburger Helper) | N08 | Shelf pasta products |
| Flavored milk, eggnog | N05 | Existing data labels flavored milk as N05 |
| Chewing gum, mints, fruit chews, marshmallows | N07 | Candy |
| Pet food and treats, flowers, vitamins and medicine | N12 | Non-food in this scheme |
| Store-brand chopped broccoli (`ALBCHOPBROCCOLI`), IQF chicken tenders | N03, N04 | Sold frozen |

## Items checked online

| Receipt text | What we found | Category |
| --- | --- | --- |
| `38480ORGNCBSTHG` (Costco) | Costco item number 38480 is fresh organic boneless skinless chicken thighs | N04 |
| `SCCAPEACH`, `SCCASTRBRY`, `SCCAKWSTBY` (Walmart) | Sparkling water from Walmart's own brand Clear American, which comes in these flavors | N09 |
| `PMGRBLUE1L` (Walmart) | A 1 liter drink; the same receipt has a bottle deposit line, and Walmart sells 1 liter Clear American blue raspberry | N09 |
| `DGTHINPEPMUSHBCN` | DiGiorno thin crust products are all frozen pizza | N11 |
| `AFICECREAMFN` (Target) | Archer Farms was a Target store brand that sold ice cream | N07 |
| `HTSCHNKGARLIC`, `35250CkrBrownRice100g`, `DOLEHRTDLGHT8`, `CAFESTEAMER` | Could not be confirmed (unclear whether pasta sauce or canned tomatoes; or product not found) | Rejected |

## Word boundaries

Item lines in WildReceipt have no spaces, for example `GVBRNSUGAR`. For this batch the annotator wrote a version with spaces, stored in the `spaced_item_text` field, for example `GV 2 RF MLK`. Only spaces may be inserted, and a comparison of the normalized text confirms that no characters changed. `build_receipt_style.py` uses this field first instead of the automatic word splitter, because the splitter cannot separate abbreviations.
