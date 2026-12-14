# Training plan for DistilBERT receipt item classification

## Goal and data

For receipts with a store, the input is "store | item name"; catalog products use the item name. The output is a single category from C01–C12 in the screenshot. Training uses 3,518 samples and validation 612. The official WildReceipt test data is not used for training or model selection.

## Checks before running

- Confirm that the project has local pretrained weights, the matching English uncased tokenizer, and a PyTorch with CUDA support.
- Compare the input_ids and attention_mask from retokenizing each JSONL text, the integer labels and the order of C01–C12 with the Arrow data, and confirm that they match.
- Verify that both training and validation cover all 12 categories. Check group overlap by receipt image or product barcode, and check overlap of normalized item names between the sets.
- The training data has 62 rows in C10 and 112 in C11. Cross-entropy is weighted by the inverse square root of the training category counts, so that large categories dominate the optimization less.
- The validation set has 557 catalog samples and 55 real receipt item lines. Both were labeled with the rules used when building the data, and synonyms, templates and similar names may still appear in both sets. Read the overall metrics together with the metrics per source.

## Training and acceptance

Initialize the body from distilbert-base-uncased, create a new 12-class classification head and update all parameters. Fixed seed 441, AdamW, learning rate 0.00002, weight decay 0.01, 10% linear warm-up followed by linear decay. Maximum input length 96, right padding trimmed per batch, 16 rows per batch, one update every two batches, gradient norm limit 1.

Train for 4 epochs, 440 parameter updates in total. After each epoch, compute accuracy and macro-F1 over the fixed 12 categories. Save the epoch with the highest macro-F1, taking the earlier one on a tie. Reload the best weights, recompute the validation metrics, and output results per category, results per source and per-item predictions. The per-source report also gives a macro-F1 computed only over categories that have real samples in that source.

To reproduce, run `python scripts/classification/train_item_classifier.py --run distilbert_items_repeat` from the repository root. See `run.json` in the same directory for the run configuration and a data summary.
