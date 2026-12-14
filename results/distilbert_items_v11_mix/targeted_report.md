# Experiment record: replacing training data by weak points (v11)

**Conclusion: adopt v11_mix.** Accuracy on real receipt items in the validation set rises from 76.4% to 78.8%; on the test set with all post-processing it rises from 71.1% to 73.5%, and Macro-F1 from 0.679 to 0.704.

## Relation to the test set

- **The choice of which data types to add was informed by the error analysis on the test set**, so the test scores are slightly optimistic. Whether to adopt v11 was decided by the validation set.
- No text or labels from the test set were used. New rows whose text equals a test item, or where one contains the other (8 characters or more), were all removed, 39 rows in total.
- For 296 test items, the highest similarity to any new row is below 0.6, and about 8 of the net gain of 11 items come from this part; only 7 items have a similarity of 0.85 or more, with no gain. The improvement does not come from near-duplicate text.
- The brand dictionary factor of 30 was also chosen with reference to the test set in the first simulation; see [postprocess_report.md](../distilbert_items_v5_aug/receipt154_v4/postprocess_report.md).

## Data

The script is [build_targeted_items.py](../../scripts/classification/build_targeted_items.py), which modifies v10_mix. The training set goes from 47,044 to 49,294 rows.

| Change | Rows |
|---|---:|
| Remove foreign-language and UK product names | −996 |
| Remove excess alcohol (keep 100 rows each of beer, wine and spirits) | −780 |
| Remove excess tobacco (keep 50 rows) | −131 |
| Asian restaurant dishes: 191 WildReceipt rows labeled one by one (labeled by an AI assistant, without a full manual review), plus 512 copies that imitate receipt style | +703 |
| Asian dishes (lxe) | +269 |
| Other restaurants and fast food (lxe) | +752 |
| Frozen vegetable abbreviations (lxe) | +532 |
| Store-brand meat and dairy abbreviations (lxe) | +523 |
| Paper products, tape, sporting goods (lxe) | +700 |
| Items with only a brand name | +498 |
| Desserts, Asian supermarket food | +180 |

The validation set gains 51 Asian restaurant items from 21 receipts that are not in the training set, for a total of 1,276 rows, of which 557 are real receipt items.

## Validation set (real receipt items, model only, mean of 3 seeds)

| | Items | v10_mix | v11_mix | Difference (95% confidence interval, resampling by receipt) |
|---|---:|---:|---:|---|
| All | 557 | 76.4% | **78.8%** | +2.4 points [+0.6, +4.1] |
| Existing items | 506 | 76.9% | 78.7% | +1.8 points [−0.2, +3.6] |
| New Asian restaurant items | 51 | 71.9% | 79.7% | +7.8 points [+2.8, +14.0] |

## Test set (452 items, seeds 441 / 442 / 443)

| | v10_mix | v11_mix |
|---|---|---|
| Model only | 311 / 301 / 314, 68.3%, F1 0.643 | 310 / 317 / 316, 69.5%, F1 0.663 |
| + brand dictionary and receipt context | 321 / 313 / 314, 69.9%, F1 0.667 | 315 / 327 / 323, 71.2%, F1 0.683 |
| + price, brand dictionary and receipt context | 327 / 314 / 323, 71.1%, F1 0.679 | 328 / 333 / 336, **73.5%**, F1 **0.704** |

Difference of v11 minus v10, 95% confidence interval from resampling by receipt: model only +1.3 points [−0.6, +3.2]; with all post-processing +2.4 points [+1.0, +3.9]. The intervals do not include the variation from changing the random seed.

Share of items classified correctly in each category with all post-processing (recall, mean of 3 seeds):

| | N01 | N02 | N03 | N04 | N05 | N06 | N07 | N08 | N09 | N10 | N11 | N12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Items | 27 | 36 | 16 | 36 | 39 | 14 | 31 | 21 | 38 | 10 | 124 | 60 |
| v10_mix | 89% | 96% | 75% | 77% | 69% | 57% | 51% | 56% | 88% | 67% | 65% | 67% |
| v11_mix | 89% | 90% | 81% | 79% | 74% | 57% | 54% | 60% | 86% | 67% | 68% | 74% |

## Notes

- **Improved**: non-food (`GOODWIPES`, `BOWL`), frozen vegetables (`GV CAULR 12`), dairy (`CHO KL 4PK`) and meals (`LG Panini`, `Ib Rich Curry`). The 25 Yang Guo Fu Malatang items rise from 56% to 65%.
- **Worse**: fresh vegetables. After frozen vegetables were added, two `WHITE GARLIC` items are classified as frozen vegetables with two of the seeds.
- **Still difficult**: about one third of prepared food and meals is wrong. The Asian restaurants in both datasets are mostly Japanese and Thai, with very few Chinese dish names.
- This test set has been used for several version comparisons. For an unbiased number, collect a new batch of receipts and test on it only once.

## Addition: chain store list

Originally there were only 19 store keywords, learned from WildReceipt. They did not recognize Yang Guo Fu Malatang and often treated its receipts as supermarket receipts. Here the chain names from the OpenStreetMap [Name Suggestion Index](https://github.com/osmlab/name-suggestion-index) (BSD-3, downloaded 2026-12-11) are added: 1,800 restaurants and fast food chains, and 2,139 supermarkets, convenience stores, pharmacies and similar. Yang Guo Fu is among the restaurants. The script is [build_chain_stores.py](../../scripts/classification/build_chain_stores.py) and the output is `data/store_types/store_keywords_chains.json`. The model was not retrained.

| v11_mix, 3 seeds | Existing 19 keywords | Only Yang Guo Fu added | Full chain list added |
|---|---|---|---|
| Validation real receipts (dictionary + context) | 79.7% | 79.7% | 79.9% (3 corrections over all seeds, 0 new errors) |
| Test set (dictionary + context) | 315 / 327 / 323, 71.2% | 326 / 329 / 329, 72.6% | 324 / 330 / 329, 72.5% |
| Test set (price + dictionary + context) | 328 / 333 / 336, 73.5%, F1 0.704 | 339 / 341 / 337, 75.0%, F1 0.712 | 338 / 342 / 333, **74.7%**, F1 **0.711** |

- **Almost all of the gain comes from one store.** The test set has 13 Yang Guo Fu receipts with 25 items, and their accuracy rises from 65.3% to 92.0%; the other items have no net gain. The overall difference is +1.2 points, 95% confidence interval [−0.1, +2.5].
- **The test set was consulted.** The list was looked up because the errors on Yang Guo Fu were seen; the full name in the list is Yangguofu Spicy Hot Pot while the receipt prints Yangguofu Malatang, and the matching rule "a sufficiently distinctive first word can stand for the full name" was also added for this reason. The validation set has no Yang Guo Fu receipts, so it can only show that the list has no side effects; it cannot prove this gain.
- **There are false matches.** `Lawson` is a Japanese convenience store, but one test receipt has a cashier with the surname Lawson, so `CHEF SPECIAL` and other items were changed to a wrong category. Removing it gives 75.1%, but this was found only by looking at the test set, so it was not removed.
