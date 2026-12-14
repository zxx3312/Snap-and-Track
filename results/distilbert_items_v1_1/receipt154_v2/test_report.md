# Item classification test on real receipts (154 pages, v2 labels)

The 452 scorable items come from 143 pages; 159 predictions are correct, the accuracy is 35.18% and the 12-category Macro-F1 is 0.3083.

Items are filtered by score_classifier in the reviewed file, and the input is layout_text, which keeps item names merged from several segments. Manually corrected names were not used for inference. The result measures classification of items that were already extracted and paired. The test rules for C07 and C08 include the category scope that was extended after training.

|Category|True items|Predicted items|Correct items|Precision|Recall|F1|
|---|---:|---:|---:|---:|---:|---:|
|C01|27.0|40|25|62.5%|92.6%|0.746|
|C02|36.0|68|30|44.1%|83.3%|0.577|
|C03|16.0|24|2|8.3%|12.5%|0.100|
|C04|36.0|20|4|20.0%|11.1%|0.143|
|C05|39.0|39|22|56.4%|56.4%|0.564|
|C06|46.0|24|13|54.2%|28.3%|0.371|
|C07|25.0|33|2|6.1%|8.0%|0.069|
|C08|38.0|119|32|26.9%|84.2%|0.408|
|C09|10.0|26|3|11.5%|30.0%|0.167|
|C10|40.0|15|0|0.0%|0.0%|0.000|
|C11|79.0|10|1|10.0%|1.3%|0.022|
|C12|60.0|34|25|73.5%|41.7%|0.532|

## Common confusions

|True category|Predicted category|Items|Input example|
|---|---|---:|---|
|C06|C08|21|Page 15 · GV BRD WHT|
|C11|C07|18|Page 13 · Lunch|
|C11|C02|16|Page 4 · Burritos|
|C07|C08|15|Page 16 · TOP RMN CHLI 070662010170|
|C12|C08|15|Page 7 · LOCK|
|C11|C09|14|Page 46 · Value Ham&Salami Suh|
|C10|C03|13|Page 18 · Twice Cooked Pork Szechuan Style|
|C10|C04|10|Page 19 · E24 Spicy Prawn Dry Pot (Spicy)|

[Per-item predictions](predictions.jsonl) · [Metrics and confusion matrix](metrics.json)
