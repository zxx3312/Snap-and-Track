# Experiment record: adding the store name to the model input (v12)

**Conclusion: under the rule set before training, v12 did not meet the adoption criterion; after seeing the test results, the project team decided to adopt v12 as the final version (2026-12-12).**

- The rule was that validation accuracy must be at least 1 point higher and Macro-F1 must not drop. v12 is only 0.2 points higher, and its Macro-F1 is 0.009 lower.
- v12 is 1.8 points higher on the test set. Because this result influenced the choice, the 75.3% of v12 is slightly optimistic, and the report should also give the 73.5% of v11, which the rule selects.

## Method

The scripts are [build_store_input.py](../../scripts/classification/build_store_input.py) and [compare_store_input.py](../../scripts/classification/compare_store_input.py).

- The input changes from "item name" to "item name [SEP] store name". The items, labels, training settings and three seeds are the same as in v11.
- Of the 49,294 training rows, a store name can be found for 32,752 (66%); half of them were dropped at random, and in the end 16,207 rows have a store name, about half of them with simulated recognition errors. Prepared food makes up 14.9% of the rows with a store name and 14.4% of the other rows.
- The store names in the validation set are labeled by hand; simulated recognition errors are added for the comparison, and the mean of 5 simulations is used.
- Price, brand dictionary and receipt context are still applied after the prediction.

## Validation set (557 real receipt items, mean of 3 seeds, store names with simulated errors)

| | v11_mix | v12 |
|---|---|---|
| Model only | 78.8%, F1 0.778 | 79.3%, F1 0.770 |
| + price, brand dictionary and receipt context | 79.9%, F1 0.788 | 80.1%, F1 0.779 |
| of which prepared food and meals, 114 items | 80.9% | 82.7% |
| of which other categories, 443 items | 79.6% | 79.4% |

The difference is +0.2 points, 95% confidence interval from resampling by receipt [−1.4, +1.9].

With the model only, v12 reaches 79.6% with clean store names and 78.5% without store names, close to the 78.8% of v11. This shows that, because store names were dropped at random in training, it also works normally when the store name is missing. In contrast, v11 never saw store names in training, and forcing them into its input at test time lowers it to 73.7%.

## Test set (452 items, seeds 441 / 442 / 443, computed only once after the validation conclusion)

| | v11_mix | v12 |
|---|---|---|
| Model only | 310 / 317 / 316, 69.5%, F1 0.663 | 328 / 319 / 323, 71.5%, F1 0.668 |
| + brand dictionary and receipt context | 315 / 327 / 323, 71.2%, F1 0.683 | 335 / 332 / 337, 74.0%, F1 0.696 |
| + price, brand dictionary and receipt context | 328 / 333 / 336, 73.5%, F1 0.704 | 342 / 339 / 340, 75.3%, F1 0.706 |

The difference with all post-processing is +1.8 points, 95% confidence interval [−0.7, +4.4], so no difference cannot be ruled out.

| Store (with all post-processing) | Items | v11_mix | v12 | Extra correct items per seed, mean |
|---|---:|---:|---:|---:|
| Yang Guo Fu Malatang | 25 | 65.3% | 97.3% | +8.0 |
| Chili Bistro | 20 | 80.0% | 100.0% | +4.0 |
| Target | 60 | 72.2% | 63.9% | −5.0 |
| Others | 347 | 74.0% | 74.3% | +1.0 |

## Notes

- **The store name mainly helps to recognize prepared food.** On the test set, prepared food rises from 68.0% to 80.4%, while the other categories drop from 75.6% to 73.4%. The gain is concentrated in two Chinese restaurants; without them, v12 gets about 4 fewer items right than v11.
- **Why the two datasets give different conclusions**: prepared food makes up 27% of the test set and 20% of the validation set, and the test set has several receipts from the same restaurant while the restaurants in the validation set are all different.
- The simulated recognition errors were designed from common cases. The appearance of store names on test receipts was seen before the design; no test labels were used.
