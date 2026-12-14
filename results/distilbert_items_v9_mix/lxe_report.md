# Experiment record: adding lxe receipt abbreviation data (v9)

**Conclusion: adopt v9_mix (v5 + lxe data) with post-processing, test accuracy 69.8%, Macro-F1 0.674, the best so far.** Using only lxe data (v9_lxe) is below v5 and is not adopted.

## Data

- [lxe/receipt-line-items-taxonomy](https://huggingface.co/datasets/lxe/receipt-line-items-taxonomy) (MIT): 7,420 real receipt lines, about 80% from restaurants; plus about 142,000 synthetic receipt lines.
- [lxe/receipt-household-lines-odbl](https://huggingface.co/datasets/lxe/receipt-household-lines-odbl) (ODbL): about 17,000 lines generated from products of the Open Food Facts family. A public release of a dataset derived from it must also use ODbL and name the source.

Each row has the receipt text, the full product name and a label from 39 classes. All labels were made by an LLM, and the author estimates that about 8% are wrong; the chain store abbreviations are also synthesized in the style of each store and are not real receipts.

## Label conversion

The script is [build_lxe_items.py](../../scripts/classification/build_lxe_items.py), and the labels are still N01–N12.

- Classes with a direct equivalent are mapped as a whole. Mixed classes such as Produce, Frozen and Pantry are split by the rightmost product word in the full product name.
- Products not covered by the v4 scheme (sugar, plant milk, cereal bars, broth, dried fruit, frozen fruit and similar) are removed.
- Rows whose text equals an item in the test, development or validation set are removed. No source receipt shares two or more lines of text with a test receipt.
- Only high-confidence rows are used, at most 2,500 per category, drawn evenly across the source classes. N03 has only 258 rows.

For identical text, the agreement with this project's manual labels is 93.4% (295/316).

## Choosing the configuration (development set, seed 441, model only)

| Configuration | Training rows | 572 supermarket items | of which 332 without a category word |
|---|---:|---:|---:|
| v5 (range over 3 seeds) | — | 53.8–55.6% | 41.9–43.7% |
| v9_lxe: lxe only | 26,615 | 68.7% | 61.4% |
| **v9_mix: v5 + lxe** | 46,221 | **72.2%** | **63.3%** |
| v9_mixmed: plus medium confidence | 47,517 | 71.9% | 63.0% |

## Test set (452 items, 3 seeds)

| | v5 | v9_lxe | v9_mix |
|---|---|---|---|
| Model only | 286 / 283 / 285, 63.0%, F1 0.584 | 282 / 277 / 278, 61.7%, F1 0.557 | 296 / 309 / 312, **67.6%**, F1 0.644 |
| + brand dictionary | 65.2%, F1 0.621 | 62.8%, F1 0.568 | 69.2%, F1 0.668 |
| + receipt context | 65.1%, F1 0.598 | 62.6%, F1 0.567 | 68.3%, F1 0.650 |
| + both | 306 / 299 / 304, 67.0%, F1 0.631 | 293 / 282 / 288, 63.6%, F1 0.578 | 314 / 319 / 314, **69.8%**, F1 0.674 |

Difference of v9_mix minus v5, 95% confidence interval from resampling by receipt: model only +4.6 points [+1.1, +8.3]; with post-processing +2.8 points [−0.2, +5.9].

F1 per category with post-processing (mean of 3 seeds):

| | N01 | N02 | N03 | N04 | N05 | N06 | N07 | N08 | N09 | N10 | N11 | N12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v5 | 0.80 | 0.83 | 0.73 | 0.56 | 0.68 | 0.51 | 0.58 | 0.49 | 0.75 | 0.28 | 0.71 | 0.66 |
| v9_lxe | 0.80 | 0.84 | 0.39 | 0.64 | 0.74 | 0.33 | 0.60 | 0.22 | 0.71 | 0.39 | 0.70 | 0.58 |
| v9_mix | 0.85 | 0.92 | 0.71 | 0.68 | 0.74 | 0.43 | 0.54 | 0.50 | 0.78 | 0.54 | 0.70 | 0.69 |

## Notes

- **lxe alone is not enough**: there are only 258 rows of frozen vegetables, and the F1 of N03 drops to 0.39; N06, N08 and N12 are also below v5.
- **The gain from post-processing gets smaller**: 4.0 points on v5 and 2.2 points on v9_mix. The context rule turns 4 correct items wrong with seed 442 and 6 with seed 443. The post-processing parameters keep the values set for v5 and were not tuned again.
- **Remaining errors**: the most common is N11 classified as N04 (41 items over 3 seeds), mostly dishes named after meat or fish, such as `Braised Pork Feet`.
- This test set has been used for several version comparisons, so the absolute scores may be slightly optimistic.
