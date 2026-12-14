# Item classification: experiment summary and final method

## 1. Conclusion

The final version is **v12**: DistilBERT reads "item name + store name", and after prediction, price, a brand dictionary and receipt context correct the result.

The baselines and the final method use the same input (item name + store name) and the same training data. They are compared on 452 real receipt items:

| Method | Accuracy | Macro-F1 |
|---|---:|---:|
| Baseline: TF-IDF + logistic regression | 64.2% | 0.574 |
| v12, model only | 71.5% | 0.668 |
| **v12 with corrections after prediction (final method)** | **75.3%** | **0.706** |
| Control: final method without the store name | 72.5% | 0.703 |

The v12 scores are the mean of 3 random seeds. The final method is 11.1 percentage points above the baseline (95% confidence interval [+6.3, +15.9]).

**When quoting 75.3%, also explain how the version was chosen.** The rule set before training v12 was to adopt it only if it beat v11 by at least 1 percentage point on the validation set. v12 was only 0.2 points higher and did not meet the rule. It was 1.8 points higher on the test set, and the team decided to adopt v12 after seeing that result, so 75.3% is slightly optimistic. The version chosen by the rule set in advance is v11, with 73.5% and Macro-F1 0.704.

## 2. Task and data

**Task:** assign one item line on a receipt (such as `GV CUT OKRA`) to one of 12 categories. See [label_scheme_v4.md](label_scheme_v4.md) for the definitions.

| | Rows | Purpose |
|---|---:|---|
| Training set | 49,294 | Train the model and collect price statistics |
| Validation set | 1,276 (557 from real receipts, 719 from product catalogs) | Choose the training epoch and compare versions |
| Test set | 452 (143 self-collected receipt pages) | Report scores |

This is the data for v11 and v12. Items from the same receipt appear in only one of the training and validation sets.

**Where the labels come from:** Open Food Facts labels are converted from its catalog categories; the lxe labels were made by its author with a large language model, and we mapped them to the 12 categories. The WildReceipt items added later (572 from supermarkets, 246 from Asian restaurants and others) were labeled one by one by an AI assistant and have not had a full human review. Disputed items in the test set were decided by a person; see `runs/paddle_layout_20261209_202137_053ddb/receipt154_review_60.md`.

**The four sources of the training set (v12):**

| Source | Rows | Content |
|---|---:|---|
| [lxe/receipt-line-items-taxonomy](https://huggingface.co/datasets/lxe/receipt-line-items-taxonomy) (MIT) | 27,320 | 3,204 real receipt lines; the rest are synthetic receipt abbreviations |
| Open Food Facts | 15,336 | Product catalog names, plus copies that imitate receipt style |
| WildReceipt | 4,984 | Real receipt items, plus copies |
| [lxe/receipt-household-lines-odbl](https://huggingface.co/datasets/lxe/receipt-household-lines-odbl) (ODbL) | 1,654 | Synthetic receipt abbreviations |

"Copies that imitate receipt style" are item names that were abbreviated, truncated or given recognition errors, for example turning `Just Juice Pineapple` into `GV JUST JU1CE PNPPL`.

## 3. How the experiments were run

### 3.1 Baselines

All three baselines are trained on the v12 training set and tested with the input `item name [SEP] store name`. They do not use price, the brand dictionary or receipt context:

- **Lookup:** finds identical text in the training set; if there is none, it predicts the largest category (prepared food and meals).
- **SBERT + logistic regression:** turns the text into a vector with `all-MiniLM-L6-v2`, then classifies it.
- **TF-IDF + logistic regression:** classifies by the frequency of single words and pairs of adjacent words.

### 3.2 DistilBERT versions

All versions use the same training settings; only the data or the input changes:

- Base model `distilbert-base-uncased`, 4 epochs, learning rate 2e-5, batch 16, gradient accumulation 2, at most 96 tokens.
- The loss is weighted by category frequency to reduce the effect of class imbalance.
- Macro-F1 is computed on the validation set after each epoch, and the best epoch is kept.
- Each version is trained once with each of the random seeds 441, 442 and 443, and the mean is reported.

Six versions are kept, each with a clear comparison:

| Version | Compared with | What changed | Question |
|---|---|---|---|
| **v5_aug** | Starting version | Open Food Facts + WildReceipt, 19,788 rows | — |
| **v9_lxe** | v9_mix | Only the two lxe datasets, 26,615 rows | Can the new data replace the existing data? |
| **v9_mix** | v5_aug | v5 + lxe, 46,221 rows | Does adding many receipt abbreviations help? |
| **v10_mix** | v9_mix | 572 newly labeled supermarket items split by receipt into training and validation, 47,044 rows | Are the scores stable with only training, validation and test sets? |
| **v11_mix** | v10_mix | Removed 1,907 irrelevant rows and added 4,157 rows for weak areas, 49,294 rows | Does adding data for weak areas help? |
| **v12** | v11_mix | Same items and labels, with the store name added to the input | Does giving the model the store name help? |

The v5 to v11 models read only the item name, and the store name is used only for receipt context after prediction; the v12 model also reads the store name.

### 3.3 Control without the store name

This uses the same v12 models without retraining. At test time the model reads only the item name, and receipt context does not use the store name either; it looks only at the other items on the same receipt.

## 4. Results

### 4.1 Comparison with the baselines

452 test items, all with the input item name + store name. DistilBERT is the mean of three seeds.

| Method | Correct | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| Lookup | 150 | 33.2% | 0.161 |
| SBERT + logistic regression | 248 | 54.9% | 0.428 |
| TF-IDF + logistic regression | 290 | 64.2% | 0.574 |
| DistilBERT v12, model only | 323 | 71.5% | 0.668 |
| **DistilBERT v12 with corrections after prediction** | **340** | **75.3%** | **0.706** |

v12 alone is 7.4 percentage points above TF-IDF (confidence interval [+2.9, +12.0]), and with the corrections it is 11.1 points above ([+6.3, +15.9]).

### 4.2 What happens without the store name

| v12, three seeds | With store name | Without store name | Difference | Confidence interval |
|---|---|---|---:|---|
| Model only | 328 / 319 / 323, 71.5%, 0.668 | 310 / 311 / 303, 68.1%, 0.656 | −3.4 points | [−6.4, −0.7] |
| With corrections | 342 / 339 / 340, 75.3%, 0.706 | 321 / 329 / 333, 72.5%, 0.703 | −2.8 points | [−5.8, −0.1] |

**Accuracy drops without the store name because prepared food gets worse:** with the corrections, prepared food falls from 80.4% to 64.8%, while the other categories rise from 73.4% to 75.4%. For example, `Classica Herbal Beef Bone Broth` is predicted as meat, poultry and seafood, and `White Rice` as grains; with the store name, the model knows they come from a restaurant, and all three seeds are correct. The affected items are concentrated in a few restaurants. Only prepared food gets worse and the other categories improve slightly, so Macro-F1 changes very little.

### 4.3 Step-by-step ablation of the corrections

This uses the same v12 models without retraining and the same dataset. It starts from DistilBERT alone and adds one part at a time. The input is always item name + store name.

| Method | Correct, three seeds | Accuracy | Gain of this step (95% confidence interval) | Macro-F1 |
|---|---|---:|---|---:|
| DistilBERT only | 328 / 319 / 323 | 71.5% | — | 0.668 |
| + brand dictionary | 332 / 326 / 330 | 72.9% | +1.3 points [+0.2, +3.0] | 0.690 |
| + receipt context | 335 / 332 / 337 | 74.0% | +1.2 points [+0.4, +2.1] | 0.696 |
| + price (final method) | 342 / 339 / 340 | **75.3%** | +1.3 points [+0.4, +2.3] | **0.706** |

Each of the three steps adds about 1.2–1.3 percentage points, +3.8 points in total (confidence interval [+1.9, +6.3]). The gain of each step depends on the order in which they are added. The brand dictionary matches only 29 of the 452 items, and its factor was chosen with reference to the test set; see section 7.

### 4.4 Comparison of versions

452 test items. Each cell shows the number correct for three seeds, the mean accuracy and Macro-F1.

| Version | Model only | With price, brand dictionary and receipt context |
|---|---|---|
| v5_aug | 286 / 283 / 285, 63.0%, 0.584 | 313 / 312 / 313, 69.2%, 0.645 |
| v9_lxe | 282 / 277 / 278, 61.7%, 0.557 | 299 / 291 / 301, 65.7%, 0.600 |
| v9_mix | 296 / 309 / 312, 67.6%, 0.644 | 319 / 322 / 325, 71.2%, 0.685 |
| v10_mix | 311 / 301 / 314, 68.3%, 0.643 | 327 / 314 / 323, 71.1%, 0.679 |
| v11_mix | 310 / 317 / 316, 69.5%, 0.663 | 328 / 333 / 336, 73.5%, 0.704 |
| **v12** | 328 / 319 / 323, 71.5%, 0.668 | 342 / 339 / 340, **75.3%**, **0.706** |

With all corrections, the differences between adjacent versions and their 95% confidence intervals (resampled by receipt):

| Comparison | Difference | Confidence interval | Clear improvement? |
|---|---:|---|---|
| v9_lxe → v9_mix | +5.5 points | [+1.8, +9.3] | Yes |
| v5 → v9_mix | +2.1 points | [−0.9, +5.0] | No |
| v9_mix → v10_mix | −0.1 points | [−1.4, +1.1] | About the same |
| v10_mix → v11_mix | +2.4 points | [+1.0, +3.9] | Yes |
| v11_mix → v12 | +1.8 points | [−0.6, +4.4] | No |
| **v5 → v12** | **+6.1 points** | [+2.4, +10.0] | **Yes** |

**What each experiment showed:**

1. **Receipt abbreviation data helps, but not on its own.** The v9_mix model alone is 4.6 points above v5 (confidence interval [+1.1, +8.3]). With lxe only, frozen vegetables have just 258 training rows, and the F1 of that category is only 0.36.
2. **Dropping the extra development set did not lower the scores.** v10 is level with v9, so only three sets are kept in the end.
3. **Adding data for weak areas works.** v11 is 2.4 points higher on the validation set (confidence interval [+0.6, +4.1]). See [targeted_report.md](../results/distilbert_items_v11_mix/targeted_report.md).
4. **The store name mainly helps with prepared food.** Compared with v11, prepared food in v12 rises from 68.0% to 80.4%, while the other categories fall from 75.6% to 73.4%, which agrees with section 4.2. The gain is concentrated in two Chinese restaurants; without them, v12 gets about 4 fewer items right than v11. See [store_input_report.md](../results/distilbert_items_v12/store_input_report.md).

## 5. Final method

```text
item name + store name ──> DistilBERT ──> 12 category probabilities ──> price ──> brand dictionary ──> receipt context ──> category and confidence
```

**Step 1: model prediction.** The input is `item name [SEP] store name`, for example `GV CUT OKRA [SEP] Walmart`. If no store name is recognized, only the item name is used. Half of the store names were removed at random during training, so the model also works without one.

Each of the next three steps multiplies the probabilities of some categories by a factor and then normalizes them again. A step is skipped when its information is missing.

**Step 2: price.** From 1,007 prices on WildReceipt training receipts, we count how often each category appears at each price level. The probability is raised for the categories where the price is more common. For example, `Crispy Pork In Sweet & Sour Glaze` at 19.95 dollars looks more like a dish than raw meat.

**Step 3: brand dictionary.** The dictionary has 4,818 brands, collected automatically from Open Food Facts: at least 20 products, with at least 70% in the same category. When one of these brands appears in the item name, the probability of its category is multiplied by 30. For example, `NISSIN CUP` does not say what it is, but the dictionary knows that Nissin is mainly instant noodles.

**Step 4: receipt context.** This decides whether the receipt comes from a restaurant or a supermarket and adjusts only the probability of "prepared food and meals": multiplied by 5 for a restaurant and by 0.3 for a supermarket. It first looks for 19 keywords in the store name (such as bistro, sushi, walmart); if none is found, it checks whether the other items on the same receipt look like prepared food.

## 6. Performance of the final version

**F1 per category (mean of 3 seeds):**

| Category | Test items | v5 | v12 |
|---|---:|---:|---:|
| N01 Fresh fruit | 27 | 0.80 | 0.87 |
| N02 Fresh vegetables | 36 | 0.89 | 0.92 |
| N03 Frozen vegetables | 16 | 0.71 | 0.71 |
| N04 Meat, poultry and seafood | 36 | 0.56 | 0.72 |
| N05 Dairy, eggs and tofu | 39 | 0.69 | 0.79 |
| N06 Bread, cereal and grains | 14 | 0.51 | 0.53 |
| N07 Desserts, candy and ice cream | 31 | 0.61 | 0.55 |
| N08 Instant noodles, pasta, canned food and snacks | 21 | 0.50 | 0.53 |
| N09 Drinks | 38 | 0.76 | 0.76 |
| N10 Condiments, sauces and cooking oil | 10 | 0.28 | 0.54 |
| N11 Prepared food and meals | 124 | 0.75 | 0.83 |
| N12 Non-food | 60 | 0.67 | 0.72 |

The weaker categories are N06, N07, N08 and N10, with F1 around 0.55 or below. N06 and N10 have very few test items, so their numbers vary more.

**Confidence can be used to pick out the items that need a manual check.** Using seed 443 as an example, items with confidence of at least 0.85:

| | Share of all items | Of these, correct |
|---|---:|---:|
| Validation set (real receipts) | 73% | 92.7% |
| Test set | 69% | 91.1% |

The proposal's goal is that automatically accepted results are at least 90% correct and that at least 50% are accepted. The item classification part meets this goal.

## 7. Limitations when reading the scores

- **This is not an end-to-end score.** The test item lines were extracted by OCR and LayoutLMv3, but lines that are not items were removed by hand and split item names were joined. Without this manual cleanup, real performance would be worse.
- **The test set influenced the method.** The error analysis on the test set guided which data was added in v11; the brand dictionary factor of 30 was chosen after comparing 3 and 30 on the test set; the choice of v12 also considered the test score.
- **A small amount of text overlaps.** 27 test items (such as `MILK`, `BANANAS`) are identical to generic item names in the training set, with 97.5% accuracy; the other 425 have 73.9%.
- **The receipts come from few sources.** Most test receipts are from a few stores in the same area, and items from the same store tend to be right or wrong together.
- **For an unbiased score**, collect another 20–30 new receipts and test only once.

## 8. Reproduction

Run from the repository root; a CUDA GPU is required. Each seed takes about 13–23 minutes on an RTX 3050. The data of each version is kept locally, so skip the first two groups of commands if you only retrain or test; those commands overwrite data and tables with the same names, and need `openfoodfacts/` and `wildreceipt/` next to the repository folder.

```powershell
# Data for v5 → v10 → v11 → v12
python scripts/classification/build_label_scheme_v4.py
python scripts/classification/add_wildreceipt_items.py
python scripts/classification/add_wildreceipt_items.py --base data/classification_v5 --added data/classification_v7/wildreceipt_added.jsonl --out data/classification_v10 --new-receipts validation
python scripts/classification/build_receipt_style.py --base data/classification_v10 --out data/classification_v10_aug --counts data/classification_v3_space/word_counts.json
python scripts/classification/build_lxe_items.py --out data/classification_v10_mix --validation data/classification_v10_aug --with-base data/classification_v10_aug
python scripts/classification/build_targeted_items.py
python scripts/classification/build_store_input.py

# Tables used by the correction steps
python scripts/classification/build_brand_table.py
python scripts/classification/build_store_types.py --no-seed --out data/store_types/store_keywords_learned.json
python scripts/classification/item_prices.py

# Train one seed (for the other two, replace 443 with 441 and 442)
python scripts/classification/tokenize_item_classification.py --data data/classification_v12 --tokenizer models/distilbert-base-uncased
python scripts/classification/train_item_classifier.py --run <new run name> --data data/classification_v12 --seed 443

# Test
python scripts/classification/evaluate_postprocess.py --run distilbert_items_v12_s443 --store-input --stores data/store_types/store_keywords_learned.json --prices data/price_table/prices.json
```

The last command should print `price+brand+context 340/452`. Leave out `--store-input` when evaluating v11 and earlier versions.

```powershell
# Control without the store name: add --no-store to the test command above; it should print 333/452

# Baselines
python scripts/classification/train_baselines.py --data data/classification_v12 --test-154 runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v4.jsonl --store-input --out results/baselines_v12_store --models-dir models/baselines_v12
```

- `build_store_types.py` uses the v5 model, so v5 must exist first.
- The training data of v5 and v9, `classification_v5_aug`, `classification_v9_lxe` and `classification_v9_mix`, is kept locally; see [lxe_report.md](../results/distilbert_items_v9_mix/lxe_report.md) for how it was built.

## 9. File locations

| Content | Location |
|---|---|
| Model weights (local, not in Git) | `models/distilbert_items_<version>`; the other two seeds have the suffixes `_s442` and `_s443` |
| Scores; per-item predictions (contain receipt text, local only) | `results/distilbert_items_<version>/receipt154_v4/postprocess_store_keywords_learned_price/` |
| Baseline scores | `results/baselines_v12_store/` |
| Scores without the store name | `results/distilbert_items_v12*/receipt154_v4/postprocess_store_keywords_learned_price_no_store/` |
| Test set labels | `runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v4.jsonl` |
| Scores of deleted versions | [version_history.md](../results/version_history.md) |
| How to connect to the web backend | [backend_design.md](backend_design.md) |
