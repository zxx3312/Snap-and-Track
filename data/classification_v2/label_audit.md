# Label review of the DistilBERT training data

This version starts from `data/classification_v1_1` and is updated with the decisions in the [manual review sheet for real receipts](../../runs/paddle_layout_20261209_202137_053ddb/receipt154_review_60.md). Training and validation data still come from WildReceipt and Open Food Facts. The 154 receipt pages are used only to define the category rules.

|Change|Training|Validation|
|---|---:|---:|
|Original items|3750|666|
|Original items relabeled|256|45|
|Misleading inputs put on hold|1|0|
|Restored from the old withheld list|1|0|
|Added from WildReceipt item regions awaiting review|38|9|
|Current items|3788|675|

## Rules and evidence

- C07 includes ordinary canned food, retail prepared dishes, packaged savory snacks and packaged convenience staples. In the training set, 20 former C03 rows and 4 former C06 rows were moved to C07. For example, sorghum cauliflower puffs are mainly sorghum flour, and basil chicken with red rice is a complete retail staple meal. Chocolate chip cookies, breakfast cereal and plain dry rice stay in C06. Lightly seasoned items that are still mainly frozen vegetables stay in C03.
- The same product can carry both frozen and canned catalog tags. For the seven-vegetable mix, retail information confirms that it is canned, so it is C07. The barcode of Pictsweet whole green beans is listed as a frozen food, so it is C03. [Mixed vegetables](https://www.hy-vee.com/aisles-online/p/2970337/thats-smart-mixed-vegetables) · [Green bean barcode and frozen food list](https://www.azdhs.gov/documents/prevention/azwic/foods/frozen-vegetables.pdf#page=27)
- Following the latest manual decision, everything that is clearly canned food is C07, including canned tuna, sardines and turkey. This is judged from a clear canned category in the catalog, the packaging or the name on the original receipt; items with evidence against it, such as pouches, cups or chilled trays, are checked separately. A metal container for cooking oil or seasoning powder does not change what the product is.
- C08 includes ready-to-drink tea, sports drinks and energy drinks sold on their own. Every restored WildReceipt sample maps to an original labeled item region; tea bags, afternoon tea that may be a set meal, refills not confirmed as separate sales, and keyword matches confused with food are excluded. Fermented milk drinks stay in C05.
- C10 and C11 are separated by how the item is sold. The names in these two training categories were checked. Records put on hold because separate pricing or set composition was unclear were not added back just because of “Set” or “Dinner”. The training counts for C10 and C11 stay at 59 and 109.
- One English input reads Sushi Rice Cooked, but the same barcode belongs to rice that must be cooked. This row was removed from supervised training. [Product with the same barcode and cooking instructions](https://www.foodland-express.com/sushi-rice/sushi-rice-obento-1-kg/)

## Checks and use

All 4416 rows in the two original splits were screened with the new rules, and the 25 withheld rows and 5440 unmapped WildReceipt regions were checked again; only candidates that these rules cover and that have clear evidence were changed. For catalog records, the local product name and original category tags were checked, and for hard cases also the ingredients for the same barcode or retail information. Screening is not the same as relabeling every original image by hand.

The [change log](label_changes.jsonl) stores the old label, new label, split, source location and evidence for each change. The [data manifest](manifest.json) stores the category distribution and file hashes. Pass `--data data/classification_v2` to the training script. `distilbert_dataset` has been rebuilt and passes the training script's own checks of label order, row-by-row tokenization, input masks, and separation of item names and source groups.

## Check of canned fish categories

The catalog entries below carry a canned category, but their name, packaging or serving information says otherwise, so they stay in the retail meat or seafood category.

|Split|Source|Product|
|---|---|---|
|train|food:0048000005571|Infusions cracked black pepper tuna infused with evoo|
|train|food:0048000003010|Chicken of the sea, to-go cups chunk white tuna in water|
|train|food:0854533003058|Wild caught albacore tuna|
|train|food:0034800002001|Wild Caught Sardines in Extra Virgin Olive Oil|
|train|food:0096619560271|TUNA STEAK|
|train|food:0036800471696|Wild Skipjack Light Tuna No Salt Added|
|train|food:0080000495235|Albacore white tuna in water pouch|
|train|food:0048000005519|Lemon & thyme wild caught tuna infused with extra virgin olive oil, herbs & spices|
|train|food:0041220768950|Light tuna lemon pepper|
|train|food:50171248|No Drain Fridge Pot Tuna Steak with a Little Sunflower Oil|
|train|food:0086600240145|Bumble bee, prime fillet, albacore tuna with chipotle & olive oil|
|train|food:4099100095777|Sweet and spicy chunk light tuna|
|train|food:9310768115689|Wild caught tuna in oil|
|train|food:0080000518026|Lightly marinated premium chunk light tuna, bold, tapatio with lime|
|train|food:0080000514240|Chunk Tuna In Water|
|train|food:0086600240909|Seasoned tuna|
|train|food:0688267571343|Light tuna|
|train|food:0086600240718|Sriracha seasoned tuna|
|train|food:9310768115719|Wild Caught Tuna Smoked Flavour|
|train|food:0080000495228|Wild Caught Albacore White Tuna In Water|
|train|food:0086600240121|Bumble bee, albacore tuna with jalapenos & olive oil|
|train|food:0194346154166|Spicy Thai Chili Chunk Light Tuna|
|train|food:0051933362574|Portside seafood co lemon & pepper light tuna|
|validation|food:5000169170052|Free Range Pork Chipolata|
