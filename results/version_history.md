# Record of deleted classification model versions

When the directories were cleaned up on 2026-12-11, the model weights, augmented data and result directories of the early versions below were deleted, and only the key numbers are kept here. The result directories of v1 and v1_1 and `data/classification_v2` had been committed to git and are still kept.

All versions are DistilBERT with batch size 16, gradient accumulation 2 and at most 96 tokens; the best epoch is chosen by validation Macro-F1. The test uses 452 scored items on 143 receipts.

| Version | Training data | Epochs / learning rate | Validation accuracy | Validation Macro-F1 | Test correct | Test accuracy | Test Macro-F1 | Test labels |
|---|---|---|---|---|---|---|---|---|
| v1_1 | classification_v1_1 | 4 / 2e-5 | 92.2% | 0.842 | 159/452 | 35.2% | 0.308 | v2 (C01–C12) |
| v2 | classification_v2 | 4 / 2e-5 | 89.9% | 0.810 | 163/452 | 36.1% | 0.318 | v2 (C01–C12) |
| v2_e8 | classification_v2 | 8 / 2e-5 | 92.3% | 0.864 | 170/452 | 37.6% | 0.354 | v2 (C01–C12) |
| v2_e8_lr1e5 | classification_v2 | 8 / 1e-5 | 90.7% | 0.840 | Not tested | — | — | — |
| v3_space | v2 + WildReceipt word splitting fix | 4 / 2e-5 | 93.2% | 0.903 | 207/452 | 45.8% | 0.403 | v2 (C01–C12) |
| v3_aug | v3_space + receipt-style augmentation | 4 / 2e-5 | 94.7% | 0.922 | 235/452 | 52.0% | 0.500 | v2 (C01–C12) |
| v4_aug | v4 label scheme + receipt-style augmentation | 4 / 2e-5 | 95.0% | 0.948 | 270/452 | 59.7% | 0.578 | v4 (N01–N12) |
| v5_aug (kept) | v4 + 558 WildReceipt items | 4 / 2e-5 | 91.9% | 0.918 | 286/452 | 63.3% | 0.579 | v4 (N01–N12) |

- Versions before v4 use the C01–C12 labels and later ones use N01–N12, so the test numbers of the two parts cannot be compared directly.
- The validation sets differ: 666 rows for v1_1, the same 675 rows for v2–v3, 807 rows for v4 and 881 rows for v5. Only numbers from the same validation set can be compared directly.
- For the mean over three seeds and the post-processing results of v5, see `distilbert_items_v5_aug/receipt154_v4/postprocess_report.md`.

## Versions deleted on 2026-12-12

After v12 was confirmed as the final version, only v5_aug, v9_lxe, v9_mix, v10_mix, v11_mix and v12 are kept, which can serve as comparisons; see the [experiment summary](../docs/experiment_summary.md). The models, results and dedicated data of the versions below were deleted; the build scripts are kept, so they can be rebuilt if needed.

The test columns give the number of correct items out of 452; several numbers correspond to seeds 441 / 442 / 443. Post-processing means the brand dictionary plus receipt context, without price.

| Version | What changed | Model only | With post-processing | Reason for deletion |
|---|---|---|---|---|
| v6_aug | v5 + 120 test receipt items | Tested only on the other 332 items, 208 correct (62.7%) | 66.3% | Training used part of the test receipts, so it cannot be compared with other versions |
| v7_aug | v5 + 572 WildReceipt supermarket items | 282 / 276 / 281 | 302 / 295 / 295 | No improvement; these items were merged into v10 |
| v8_p50_aug | v5 + copies with the category word removed (50% sampled) and samples with only a brand name | 282 / 276 / 286 | 293 / 289 / 290 | Below v5 (306 / 299 / 304) |
| v8_p25_aug, v8_p100_aug | Same as above, with 25% and 100% sampled | Not tested | Not tested | Only used to choose the sampling rate |
| v9_mixmed | v9_mix + lxe labels with medium confidence | Not tested | Not tested | Only used to choose the configuration; 71.9% on the 572 supermarket items, against 72.2% for v9_mix |

Why v8 brought no improvement: the model learned brand information from the new samples, which duplicates the brand dictionary; it also became more likely to classify restaurant dishes as packaged products. Errors on prepared food in the test set (three seeds combined) rose from 158 to 175.
