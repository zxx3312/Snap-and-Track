# 商品分类训练数据 v12

最终版商品分类模型 v12 使用的训练集和验证集。实验说明见 [experiment_summary.md](../../docs/experiment_summary.md)，类别定义见 [label_scheme_v4.md](../../docs/label_scheme_v4.md)。

| 文件 | 行数 |
|---|---:|
| `train.jsonl` | 49,294 |
| `validation.jsonl` | 1,276 |
| `manifest.json` | 类别名称、各类条数和校验值 |

主要字段：`text` 是模型输入（商品名，或 `商品名 [SEP] 店名`），`category_id` 是类别 N01–N12，`source` 是来源，`origin` 指向来源中的原始条目。

训练前先生成分词后的数据，这部分没有放进仓库：

```powershell
python scripts/classification/tokenize_item_classification.py --data data/classification_v12 --tokenizer models/distilbert-base-uncased
```

## 来源与许可

| `source` | 来源 | 许可 | 训练集行数 |
|---|---|---|---:|
| `openfoodfacts` | [Open Food Facts](https://world.openfoodfacts.org) | ODbL 1.0 | 15,336 |
| `lxe_off`、`lxe_catalog` | [lxe/receipt-household-lines-odbl](https://huggingface.co/datasets/lxe/receipt-household-lines-odbl) | ODbL 1.0 | 1,654 |
| `lxe_synth`、`lxe_household`、`lxe_real` | [lxe/receipt-line-items-taxonomy](https://huggingface.co/datasets/lxe/receipt-line-items-taxonomy) | MIT | 27,320 |
| `wildreceipt` | WildReceipt 公开小票数据集 | 以原发布方说明为准 | 4,984 |

我们对数据做了筛选、类别映射、补充标注，并生成了模仿小票写法的副本。

本数据集包含由 ODbL 数据库派生的内容，按 [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供。再次公开使用或修改后的版本时，需要注明来源并沿用相同许可。各来源自身的条款仍然适用。
