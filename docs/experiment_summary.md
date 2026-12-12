# 商品分类实验总结与最终方法

## 1. 结论

最终版本是 **v12**：DistilBERT 读取“商品名 + 店名”，预测之后再用价格、品牌词典和小票上下文修正结果。

基线和最终方法使用相同的输入（商品名 + 店名）和相同的训练数据，在 452 条真实小票商品上比较：

| 方法 | 准确率 | Macro-F1 |
|---|---:|---:|
| 基线：TF-IDF + 逻辑回归 | 64.2% | 0.574 |
| v12，仅模型 | 71.5% | 0.668 |
| **v12，加预测后修正（最终方法）** | **75.3%** | **0.706** |
| 对照：最终方法去掉店名 | 72.5% | 0.703 |

v12 的成绩是 3 个随机种子的平均。最终方法比基线高 11.1 个百分点（95% 置信区间 [+6.3, +15.9]）。

**引用 75.3% 时要一并说明版本是怎么选的。** 训练 v12 之前定下的规则是：在验证集上比 v11 高至少 1 个百分点才采用。v12 只高 0.2 个百分点，没有达到。它在测试集上高 1.8 个百分点，项目组看到这个结果后决定采用 v12，所以 75.3% 略偏乐观。按事先规则选出的是 v11，成绩为 73.5%，Macro-F1 0.704。

## 2. 任务与数据

**任务：** 把小票上的一行商品（如 `GV CUT OKRA`）分到 12 类。类别定义见 [label_scheme_v4.md](label_scheme_v4.md)。

| | 条数 | 用途 |
|---|---:|---|
| 训练集 | 49,294 | 训练模型，统计价格规律 |
| 验证集 | 1,276（557 条来自真实小票，719 条来自商品目录） | 选训练轮次、比较版本 |
| 测试集 | 452（143 页自己收集的小票） | 报告成绩 |

以上是 v11 和 v12 的数据。同一张小票的商品只出现在训练集或验证集的其中一个。

**标签怎么来的：** Open Food Facts 按商品目录的分类转换；lxe 的标签由其作者用大语言模型标注，我们再映射到 12 类。后来补充的 WildReceipt 商品（超市 572 条、亚洲餐馆等 246 条）由 AI 助手逐条标注，尚未经过全面的人工复核。测试集中有争议的商品由人工裁定，见 `runs/paddle_layout_20261209_202137_053ddb/receipt154_review_60.md`。

**训练集的四个来源（v12）：**

| 来源 | 行数 | 内容 |
|---|---:|---|
| [lxe/receipt-line-items-taxonomy](https://huggingface.co/datasets/lxe/receipt-line-items-taxonomy)（MIT） | 27,320 | 真实小票行 3,204 条，其余为合成的小票缩写 |
| Open Food Facts | 15,336 | 商品目录名称，加上模仿小票写法的副本 |
| WildReceipt | 4,984 | 真实小票商品，加上副本 |
| [lxe/receipt-household-lines-odbl](https://huggingface.co/datasets/lxe/receipt-household-lines-odbl)（ODbL） | 1,654 | 合成的小票缩写 |

“模仿小票写法的副本”指对商品名做缩写、截断、加入识别错误，例如把 `Just Juice Pineapple` 变成 `GV JUST JU1CE PNPPL`。

## 3. 实验怎么进行

### 3.1 基线

三个基线都用 v12 的训练集训练，测试时输入 `商品名 [SEP] 店名`，不使用价格、品牌词典和小票上下文：

- **查表：** 在训练集中找完全相同的文字，找不到时判为最多的一类（熟食与餐食）。
- **SBERT + 逻辑回归：** 用 `all-MiniLM-L6-v2` 把文字转成向量，再分类。
- **TF-IDF + 逻辑回归：** 按单词和相邻两个单词的频率分类。

### 3.2 DistilBERT 各版本

所有版本用同一套训练设置，只改变数据或输入：

- 基础模型 `distilbert-base-uncased`，4 轮，学习率 2e-5，batch 16，梯度累积 2，最长 96 个 token。
- 损失按类别频率加权，减轻类别不均衡。
- 每轮在验证集上计算 Macro-F1，保留最好的一轮。
- 每个版本用随机种子 441、442、443 各训练一次，报告平均值。

保留的六个版本，每个都有明确的对照对象：

| 版本 | 与谁对照 | 改变了什么 | 要回答的问题 |
|---|---|---|---|
| **v5_aug** | 起始版本 | Open Food Facts + WildReceipt，19,788 行 | — |
| **v9_lxe** | v9_mix | 只用 lxe 的两个数据集，26,615 行 | 新数据能否取代原有数据？ |
| **v9_mix** | v5_aug | v5 + lxe，46,221 行 | 加入大量小票缩写有没有用？ |
| **v10_mix** | v9_mix | 572 条新标注的超市商品按小票分入训练集和验证集，47,044 行 | 只保留训练、验证、测试三个集合后，成绩是否稳定？ |
| **v11_mix** | v10_mix | 去掉 1,907 行无关数据，针对弱项补 4,157 行，49,294 行 | 按弱项补数据有没有用？ |
| **v12** | v11_mix | 商品和标签不变，输入加上店名 | 店名放进模型有没有用？ |

v5 到 v11 的模型只读取商品名，店名只用于预测后的小票上下文；v12 的模型同时读取店名。

### 3.3 去掉店名的对照

使用同一组 v12 模型，不重新训练。测试时模型只读取商品名，小票上下文也不使用店名，只看同一张小票上的其他商品。

## 4. 结果

### 4.1 与基线比较

测试集 452 条，输入都是商品名 + 店名。DistilBERT 为三个种子的平均。

| 方法 | 答对 | 准确率 | Macro-F1 |
|---|---:|---:|---:|
| 查表 | 150 | 33.2% | 0.161 |
| SBERT + 逻辑回归 | 248 | 54.9% | 0.428 |
| TF-IDF + 逻辑回归 | 290 | 64.2% | 0.574 |
| DistilBERT v12，仅模型 | 323 | 71.5% | 0.668 |
| **DistilBERT v12，加预测后修正** | **340** | **75.3%** | **0.706** |

v12 仅模型比 TF-IDF 高 7.4 个百分点（置信区间 [+2.9, +12.0]），加修正后高 11.1 个百分点（[+6.3, +15.9]）。

### 4.2 去掉店名会怎样

| v12，三个种子 | 有店名 | 去掉店名 | 差值 | 置信区间 |
|---|---|---|---:|---|
| 仅模型 | 328 / 319 / 323，71.5%，0.668 | 310 / 311 / 303，68.1%，0.656 | −3.4 点 | [−6.4, −0.7] |
| 加预测后修正 | 342 / 339 / 340，75.3%，0.706 | 321 / 329 / 333，72.5%，0.703 | −2.8 点 | [−5.8, −0.1] |

**去掉店名后准确率下降，原因是熟食变差：** 加修正后，熟食从 80.4% 降到 64.8%，其他类别从 73.4% 升到 75.4%。例如 `Classica Herbal Beef Bone Broth` 被判为肉禽水产，`White Rice` 被判为粮食；有店名时，模型知道它们来自餐馆，三个种子都判对。受影响的商品集中在少数几家餐馆。因为只有熟食一类受损，其他类别略有改善，Macro-F1 变化很小。

### 4.3 预测后修正的逐步消融

使用同一组 v12 模型，不重新训练，数据集不变。从只用 DistilBERT 开始，每次加一个部分。输入都是商品名 + 店名。

| 方法 | 三个种子答对 | 准确率 | 这一步提高（95% 置信区间） | Macro-F1 |
|---|---|---:|---|---:|
| 只用 DistilBERT | 328 / 319 / 323 | 71.5% | — | 0.668 |
| + 品牌词典 | 332 / 326 / 330 | 72.9% | +1.3 点 [+0.2, +3.0] | 0.690 |
| + 小票上下文 | 335 / 332 / 337 | 74.0% | +1.2 点 [+0.4, +2.1] | 0.696 |
| + 价格（最终方法） | 342 / 339 / 340 | **75.3%** | +1.3 点 [+0.4, +2.3] | **0.706** |

三步各提高约 1.2–1.3 个百分点，合计 +3.8 个百分点（置信区间 [+1.9, +6.3]）。各步的提高与加入顺序有关。品牌词典只匹配到 452 条中的 29 条，它的系数参考了测试集，见第 7 节。

### 4.4 各版本比较

测试集 452 条，每格为三个种子答对的条数、平均准确率和 Macro-F1。

| 版本 | 仅模型 | 加价格、品牌词典和小票上下文 |
|---|---|---|
| v5_aug | 286 / 283 / 285，63.0%，0.584 | 313 / 312 / 313，69.2%，0.645 |
| v9_lxe | 282 / 277 / 278，61.7%，0.557 | 299 / 291 / 301，65.7%，0.600 |
| v9_mix | 296 / 309 / 312，67.6%，0.644 | 319 / 322 / 325，71.2%，0.685 |
| v10_mix | 311 / 301 / 314，68.3%，0.643 | 327 / 314 / 323，71.1%，0.679 |
| v11_mix | 310 / 317 / 316，69.5%，0.663 | 328 / 333 / 336，73.5%，0.704 |
| **v12** | 328 / 319 / 323，71.5%，0.668 | 342 / 339 / 340，**75.3%**，**0.706** |

加全部修正后，相邻版本的差值和 95% 置信区间（按小票重抽样）：

| 对比 | 差值 | 置信区间 | 能否确定有提升 |
|---|---:|---|---|
| v9_lxe → v9_mix | +5.5 点 | [+1.8, +9.3] | 能 |
| v5 → v9_mix | +2.1 点 | [−0.9, +5.0] | 不能 |
| v9_mix → v10_mix | −0.1 点 | [−1.4, +1.1] | 基本持平 |
| v10_mix → v11_mix | +2.4 点 | [+1.0, +3.9] | 能 |
| v11_mix → v12 | +1.8 点 | [−0.6, +4.4] | 不能 |
| **v5 → v12** | **+6.1 点** | [+2.4, +10.0] | **能** |

**每个实验得到的结论：**

1. **小票缩写数据有用，但不能单独使用。** v9_mix 仅模型比 v5 高 4.6 点（置信区间 [+1.1, +8.3]）。只用 lxe 时，冷冻蔬菜只有 258 条训练数据，该类 F1 只有 0.36。
2. **取消额外的开发集没有损失成绩。** v10 与 v9 持平，因此最终只保留三个集合。
3. **按弱项补数据有效。** v11 在验证集上高 2.4 点（置信区间 [+0.6, +4.1]）。详见 [targeted_report.md](../results/distilbert_items_v11_mix/targeted_report.md)。
4. **店名主要帮助判断熟食。** 与 v11 相比，v12 的熟食从 68.0% 升到 80.4%，其他类别从 75.6% 降到 73.4%，与 4.2 节一致。增益集中在两家中餐馆，去掉它们后 v12 比 v11 少对约 4 条。详见 [store_input_report.md](../results/distilbert_items_v12/store_input_report.md)。

## 5. 最终方法

```text
商品名 + 店名 ──> DistilBERT ──> 12 类概率 ──> 价格 ──> 品牌词典 ──> 小票上下文 ──> 类别与置信度
```

**第 1 步：模型预测。** 输入为 `商品名 [SEP] 店名`，例如 `GV CUT OKRA [SEP] Walmart`。识别不出店名时只输入商品名。训练时随机去掉了一半店名，所以缺少店名也能工作。

后面三步都是把某些类别的概率乘以一个系数，再重新归一化。没有相应信息时跳过该步。

**第 2 步：价格。** 从 WildReceipt 训练小票的 1,007 个价格中，统计每一类商品在各个价位出现的多少。价格更常见于哪一类，就调高哪一类的概率。例如 19.95 美元的 `Crispy Pork In Sweet & Sour Glaze` 更像一道菜，而不是生肉。

**第 3 步：品牌词典。** 词典有 4,818 个品牌，由 Open Food Facts 自动统计：至少 20 个商品，且 70% 以上属于同一类。商品名中出现这些品牌时，对应类别的概率乘以 30。例如 `NISSIN CUP` 没有写明是什么，词典知道 Nissin 主要是方便面。

**第 4 步：小票上下文。** 判断小票来自餐馆还是超市，只调整“熟食与餐食”的概率：餐馆乘以 5，超市乘以 0.3。先查店名中的 19 个关键词（如 bistro、sushi、walmart）；查不到时，看同一张小票上其他商品像不像熟食。

## 6. 最终版本的表现

**各类别 F1（3 种子平均）：**

| 类别 | 测试条数 | v5 | v12 |
|---|---:|---:|---:|
| N01 新鲜水果 | 27 | 0.80 | 0.87 |
| N02 新鲜蔬菜 | 36 | 0.89 | 0.92 |
| N03 冷冻蔬菜 | 16 | 0.71 | 0.71 |
| N04 肉禽水产 | 36 | 0.56 | 0.72 |
| N05 乳制品、鸡蛋与豆腐 | 39 | 0.69 | 0.79 |
| N06 面包、谷物与粮食 | 14 | 0.51 | 0.53 |
| N07 甜点、糖果与冰淇淋 | 31 | 0.61 | 0.55 |
| N08 方便面、面食、罐头与零食 | 21 | 0.50 | 0.53 |
| N09 饮料 | 38 | 0.76 | 0.76 |
| N10 调味品、酱料与食用油 | 10 | 0.28 | 0.54 |
| N11 熟食与餐食 | 124 | 0.75 | 0.83 |
| N12 非食品 | 60 | 0.67 | 0.72 |

较弱的是 N06、N07、N08 和 N10，F1 都在 0.55 左右或以下。N06 和 N10 的测试条数很少，数字波动较大。

**置信度可以用来筛选需要人工核对的商品。** 以种子 443 为例，置信度达到 0.85 的商品：

| | 占全部商品 | 其中分类正确 |
|---|---:|---:|
| 验证集（真实小票） | 73% | 92.7% |
| 测试集 | 69% | 91.1% |

Proposal 的目标是自动接受的结果至少 90% 正确，且至少接受 50%。商品分类这一部分达到了这个目标。

## 7. 解读成绩时的限制

- **这不是端到端成绩。** 测试用的商品行由 OCR 和 LayoutLMv3 提取，但人工去掉了不是商品的行，并合并了被拆开的商品名。没有人工整理时，实际效果会更差。
- **测试集对方法有影响。** v11 补哪些类型的数据，参考了测试集的错误分析；品牌词典的系数 30 是在测试集上比较 3 和 30 后选的；采用 v12 也参考了测试成绩。
- **有少量文字重合。** 27 条测试商品（如 `MILK`、`BANANAS`）与训练集中的通用商品名相同，准确率 97.5%；其余 425 条为 73.9%。
- **小票来源集中。** 测试小票多来自同一地区的几家店，同一家店的商品会一起对或一起错。
- **需要无偏的成绩时**，应另外收集 20–30 张新小票，只测一次。

## 8. 复现

在仓库根目录运行，需要 CUDA GPU。RTX 3050 上每个种子约 13–23 分钟。各版本的数据已保留在本地，只重新训练或测试时跳过前两组命令；这些命令会覆盖同名的数据和表格，并需要仓库同级目录下的 `openfoodfacts/` 和 `wildreceipt/`。

```powershell
# v5 → v10 → v11 → v12 的数据
python scripts/classification/build_label_scheme_v4.py
python scripts/classification/add_wildreceipt_items.py
python scripts/classification/add_wildreceipt_items.py --base data/classification_v5 --added data/classification_v7/wildreceipt_added.jsonl --out data/classification_v10 --new-receipts validation
python scripts/classification/build_receipt_style.py --base data/classification_v10 --out data/classification_v10_aug --counts data/classification_v3_space/word_counts.json
python scripts/classification/build_lxe_items.py --out data/classification_v10_mix --validation data/classification_v10_aug --with-base data/classification_v10_aug
python scripts/classification/build_targeted_items.py
python scripts/classification/build_store_input.py

# 修正步骤用到的表
python scripts/classification/build_brand_table.py
python scripts/classification/build_store_types.py --no-seed --out data/store_types/store_keywords_learned.json
python scripts/classification/item_prices.py

# 训练一个种子（另外两个把 443 换成 441、442）
python scripts/classification/tokenize_item_classification.py --data data/classification_v12 --tokenizer models/distilbert-base-uncased
python scripts/classification/train_item_classifier.py --run <新的运行名> --data data/classification_v12 --seed 443

# 测试
python scripts/classification/evaluate_postprocess.py --run distilbert_items_v12_s443 --store-input --stores data/store_types/store_keywords_learned.json --prices data/price_table/prices.json
```

最后一条命令应输出 `price+brand+context 340/452`。评估 v11 及更早的版本时去掉 `--store-input`。

```powershell
# 去掉店名的对照：在上面的测试命令后加 --no-store，应输出 333/452

# 基线
python scripts/classification/train_baselines.py --data data/classification_v12 --test-154 runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v4.jsonl --store-input --out results/baselines_v12_store --models-dir models/baselines_v12
```

- `build_store_types.py` 会用到 v5 的模型，所以需要先有 v5。
- v5 和 v9 的训练数据 `classification_v5_aug`、`classification_v9_lxe`、`classification_v9_mix` 保留在本地，构建方法见 [lxe_report.md](../results/distilbert_items_v9_mix/lxe_report.md)。

## 9. 文件位置

| 内容 | 位置 |
|---|---|
| 模型权重（本地，不进 Git） | `models/distilbert_items_<版本>`，另外两个种子带后缀 `_s442`、`_s443` |
| 成绩；逐条预测（含小票文字，只存本地） | `results/distilbert_items_<版本>/receipt154_v4/postprocess_store_keywords_learned_price/` |
| 基线成绩 | `results/baselines_v12_store/` |
| 去掉店名的成绩 | `results/distilbert_items_v12*/receipt154_v4/postprocess_store_keywords_learned_price_no_store/` |
| 测试集标签 | `runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v4.jsonl` |
| 已删除版本的成绩 | [version_history.md](../results/version_history.md) |
| 怎样接入网页后端 | [backend_design.md](backend_design.md) |
