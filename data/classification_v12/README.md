# Item classification training data v12

Training and validation sets used by the final item classifier v12. See [experiment_summary.md](../../docs/experiment_summary.md) for the experiments and [label_scheme_v4.md](../../docs/label_scheme_v4.md) for the category definitions.

| File | Rows |
|---|---:|
| `train.jsonl` | 49,294 |
| `validation.jsonl` | 1,276 |
| `manifest.json` | Category names, rows per category and checksums |

Main fields: `text` is the model input (the item name, or `item name [SEP] store name`), `category_id` is the category N01–N12, `source` is the source, and `origin` points to the original entry in that source.

Generate the tokenized data before training; it is not included in the repository:

```powershell
python scripts/classification/tokenize_item_classification.py --data data/classification_v12 --tokenizer models/distilbert-base-uncased
```

## Sources and licenses

| `source` | Source | License | Training rows |
|---|---|---|---:|
| `openfoodfacts` | [Open Food Facts](https://world.openfoodfacts.org) | ODbL 1.0 | 15,336 |
| `lxe_off`, `lxe_catalog` | [lxe/receipt-household-lines-odbl](https://huggingface.co/datasets/lxe/receipt-household-lines-odbl) | ODbL 1.0 | 1,654 |
| `lxe_synth`, `lxe_household`, `lxe_real` | [lxe/receipt-line-items-taxonomy](https://huggingface.co/datasets/lxe/receipt-line-items-taxonomy) | MIT | 27,320 |
| `wildreceipt` | WildReceipt public receipt dataset | See the original publisher's terms | 4,984 |

We filtered the data, mapped the categories, added labels, and generated copies that imitate how receipts abbreviate names.

This dataset contains content derived from ODbL databases and is provided under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). If you publicly use it or a modified version of it, you must credit the sources and keep the same license. The terms of each source still apply.
