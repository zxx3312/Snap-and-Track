# Post-processing with the brand dictionary and receipt context: evaluation results

A post-processing layer is added after the output of the classification model, without retraining the model. See [postprocess_items.py](../../../scripts/classification/postprocess_items.py) for the implementation and [evaluate_postprocess.py](../../../scripts/classification/evaluate_postprocess.py) for the evaluation.

## Method

**Brand dictionary** ([build_brand_table.py](../../../scripts/classification/build_brand_table.py), output `data/brand_table/brands.json`)

- Scan the Open Food Facts food and beauty databases and count which category the products of each brand fall into.
- Keep brands with at least 20 products and more than 70% in one category, and remove single-word brands that are also common product words (such as classic and surf). 4818 brands in total.
- When a dictionary brand appears in the item text, the probability of that brand's category is multiplied by 30.

**Receipt context** ([build_store_types.py](../../../scripts/classification/build_store_types.py), output `data/store_types/`)

- The store name comes from the `MERCHANT` field that LayoutLMv3 recognizes on each page, as in actual inference.
- Store type keywords are learned from WildReceipt: first, without looking at the store name, the 1222 receipts with a store name are given a type (a tip line or prepared food for more than half of the items means restaurant; no tip, no prepared food and at least two grocery items means supermarket); then store name words that appear on at least 4 receipts and belong to one type more than 85% of the time are kept. 19 keywords were learned.
- There is also a list of general seed words (general words such as restaurant, cafe and grill, and the names of the largest US restaurant and supermarket chains), written from common knowledge; merged with the learned words there are 56 in total.
- If the store is a restaurant, the probability of "Prepared food and meals" is multiplied by 5; if it is a supermarket, by 0.3. When the store type cannot be recognized, the mean prepared food probability of the other items on the same receipt is used instead (≥ 0.5 counts as a restaurant, < 0.2 as a supermarket).

Origin of the factors:

- The brand factor of 30 **was chosen with reference to the test set**: the simulation before the implementation compared ×3 (2 corrections) and ×30 (11 corrections) on the 452 test items, and the latter was adopted. An earlier statement in this report, "not tuned on the test set", was wrong.
- It was checked afterwards on the 506 real receipt items of the validation set (v10_mix with seeds 441 / 442): without the dictionary 386 / 393 correct, ×10 gives 393 / 395, ×30 gives 392 / 395 and ×100 gives 392 / 395. Above ×10 there is almost no difference.
- For the store type factors (×5, ×0.3) and the same-receipt thresholds (0.5, 0.2), only this one set was tried; no other values were compared.

## Results: v5 model, 452 real receipt items

The training data of v5 contains no real receipts.

| Setting | Learned keywords only | Learned keywords + seed words |
| --- | --- | --- |
| Original model | 63.3% (286) | 63.3% (286) |
| Brand dictionary only | 65.7% (297) | 65.7% (297) |
| Receipt context only | 65.3% (295) | 65.5% (296) |
| **Both** | **67.7% (306)** | **67.9% (307)** |
| Macro-F1 with both | 0.627 | 0.628 |

In neither setting was an originally correct item changed to a wrong one.

**F1 per category (seed word version)**

| Category | Original model | Both |
| --- | ---: | ---: |
| N04 Meat, poultry and seafood | 0.539 | 0.612 |
| N05 Dairy, eggs and tofu | 0.638 | 0.696 |
| N06 Bread and grains | 0.483 | 0.533 |
| N07 Desserts and ice cream | 0.567 | 0.610 |
| N08 Instant noodles, canned food and snacks | 0.233 | 0.511 |
| N11 Prepared food and meals | 0.654 | 0.715 |
| The other 6 categories | | Unchanged or almost unchanged |

**Corrected items**

- Brand dictionary (11 items): `NISSIN CUP` (4 items), `NISSIN BLOCK` (2 items), `NISSIN`, `Sargento`, `FAIRLIFE`, `HAAGEN DAZS`, `POST SOLD CRISE`.
- Receipt context (10 items): `Napa Cabbage W. Dry Prawn` (3 items), `E24 Spicy Prawn Dry Pot` (2 items), `Spicy Crispy Dried Anchovies`, `McDouble M) Deal`, `Nugget`, and on supermarket receipts `GG BEEF` and `CHOICE BNLS CHUCK DE`.

**Coverage and accuracy of the store type**

| | Learned keywords only | With seed words |
| --- | ---: | ---: |
| Pages with a recognized type | 24 / 143 | 39 / 143 |
| of which with a wrong type | 0 | 0 |
| Items judged from other items on the same receipt instead | 195 | 178 |

## Results: 332 held-out receipt items

These 332 items are the held-out part of the v6 experiment; v6 saw the other 120 items in training. Almost all Chinese dish names are on the training side, so the gain from context is small here.

| Setting | v5 | v6 |
| --- | ---: | ---: |
| Original model | 62.9% | 62.7% |
| Brand dictionary only | 66.3% | 65.7% |
| Receipt context only | 63.6% | 63.3% |
| Both | 66.9% | 66.3% |

## Limitations

- **The brand dictionary does not help with supermarket store brands.** Great Value, Good & Gather and Kroger products spread over all categories and are correctly kept out of the dictionary, yet they are common in the test set.
- **Store type coverage is low.** The store names in WildReceipt are almost all different, so only 19 stable keywords can be learned. For example, target has a purity of 83% in WildReceipt, below the 85% threshold; local delivery platforms such as chowbus are in no word list.
- **Context only adjusts the boundary between "prepared food" and the other categories**; it does not help with abbreviations and OCR errors.
- **Errors with very high confidence cannot be corrected**; for example, `BWI ROLL` (paper towels) is classified as prepared food with a confidence of 0.98.
- The seed words were written from common knowledge, and mcdonald, burger king, walmart and target among them also appear in the test set; they add only 1 more correction, so the "Learned keywords only" column is recommended for reporting.
