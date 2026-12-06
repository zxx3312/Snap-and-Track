# Snap-and-Track

CS 441 小票识别项目。第一阶段已完成 LayoutLMv3 在 WildReceipt + CORD 上的微调，
后续接入真实 OCR、商品与金额配对、DistilBERT 消费分类和自采测试集评估。

## 文件位置

```text
Snap-and-Track/
├── notebooks/01_train_layoutlmv3_colab.ipynb              # 唯一的 Stage 1 Colab 训练入口
├── notebooks/02_train_categorization_baseline_colab.ipynb  # Stage 2 消费分类 baseline Colab 入口
├── src/receipt_layoutlmv3.py                               # Stage 1 数据转换、指标和推理代码
├── src/expense_categorizer_baseline.py                     # Stage 2 12 类映射、查表法、TF-IDF+LR 与商品配对原型
├── scripts/build_layoutlmv3_notebook.py                    # 将 Stage 1 源码嵌入训练 notebook
├── scripts/build_categorizer_notebook.py                   # 将 Stage 2 baseline 源码嵌入训练 notebook
├── tests/test_layoutlmv3_pipeline.py                       # Stage 1 离线检查
├── tests/test_categorizer_baseline.py                      # Stage 2 baseline 离线检查
├── results/layoutlmv3_v3/                                  # 已运行 notebook、真实指标和图表
├── docs/project_proposal.docx                              # 项目 proposal
├── models/                                                 # 本地模型 ZIP；权重不进入 Git
├── data/raw/                                               # 后续原始小票；数据不进入 Git
├── archive/notebooks/                                      # 原 v2/v3 notebook 副本，仅本地保留
└── testset.pdf                                             # 已跟踪的旧文件，当前被占用，暂留原位
```

## 在 Colab 训练

只上传 [`notebooks/01_train_layoutlmv3_colab.ipynb`](notebooks/01_train_layoutlmv3_colab.ipynb)，
选择 **T4 GPU**，从上到下运行。不需要上传其他文件；WildReceipt、CORD 和预训练权重
都在 Colab 下载。Open Food Facts 用于后续分类阶段，本 notebook 不使用它。

默认完整训练 5 个 epoch，最后下载包含最佳模型、processor、标签映射、验证报告和推理代码的 ZIP。
`SMOKE_TEST=True` 仅运行 10 步调试，不能作为正式结果。
设置 `USE_GOOGLE_DRIVE=True` 可持久保存 checkpoint；续训使用 `RESUME_FROM_CHECKPOINT=True`。

当前入口已包含 WildReceipt 尺寸审计、CORD 图片字典解码、`sub_total.*` / `subtotal.*`
标签兼容和加载前的标签检查。归档 notebook 不再由构建脚本更新。

## 已完成的训练

原始运行记录保存在 [`results/layoutlmv3_v3/training_run.ipynb`](results/layoutlmv3_v3/training_run.ipynb)，
JSON、CSV 和图表从下载的模型 ZIP 原样提取。训练使用 1,938 张小票，公开验证使用 227 张；
完成 5 个 epoch / 610 步，训练耗时约 33.3 分钟。

| 公开验证指标 | 结果 |
| --- | ---: |
| 已标注词 accuracy | 97.23% |
| 字段 micro-F1（不含 O） | 96.92% |
| 固定字段集合 macro-F1（不含 O） | 69.75% |

详见 [指标 JSON](results/layoutlmv3_v3/public_validation_metrics.json)、
[各字段结果](results/layoutlmv3_v3/public_validation_per_field.csv)、
[训练曲线](results/layoutlmv3_v3/training_curves.png) 和
[模型清单](results/layoutlmv3_v3/model_manifest.json)。

这些成绩基于公开数据的人工文字和位置框，属于词级字段识别结果。
未标注词不计分，少样本字段仍较弱；固定 macro-F1 还包括验证集中没有样本的字段。
这不是照片经 OCR 后的端到端成绩，也不是最终自采测试集成绩。
本模型的 21 个字段标签（含 O）与消费分类的 12 类是不同任务。
WildReceipt 的模糊商品价格保留为 `ITEM_PRICE_UNSPECIFIED`，不能直接作为整行金额。

## 模型保存与分享

当前模型包在本地 `models/layoutlmv3_receipts_v3_model.zip`（约 448 MiB），已加入忽略规则。
代码、训练入口、proposal 和轻量结果可提交到 GitHub；模型 ZIP 单独保存。

GitHub 普通 Git [不接受超过 100 MiB 的文件](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)。
需要分享模型时，可把现有 ZIP 上传为 [GitHub Release 附件](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
或放到 Google Drive，再在这里补上下载链接。目前尚未发布模型下载链接。
解压后使用 ZIP 内的 `model/`、`receipt_layoutlmv3.py` 和 `requirements_inference.txt`；推理示例见训练 notebook 最后一节。

原始小票建议放 `data/raw/`。本次整理时根目录 `testset.pdf` 被其他程序占用，保留原位。
它此前已被 Git 跟踪，新增 `.gitignore` 不会自动取消跟踪或移除历史版本；本次没有改写 Git 历史。
训练 notebook 不读取这份 PDF，也不使用公开 benchmark test split 作为最终测试集。

## 修改与检查

修改 `src/receipt_layoutlmv3.py` 或构建脚本后，在仓库根目录运行：

```bash
python scripts/build_layoutlmv3_notebook.py
python -m pytest tests/test_layoutlmv3_pipeline.py -q -p no:cacheprovider
```

构建只更新唯一训练入口，不覆盖 `results/` 中的已完成运行。测试使用合成数据、小词表和随机初始化的极小模型，
不下载训练数据或预训练权重。下一阶段先验证真实 OCR 到字段预测的流程，再完成商品金额配对、分类 baseline / DistilBERT 和自采数据评估。

## Stage 2 消费分类 Baseline（已新增可运行模板）

只上传 [`notebooks/02_train_categorization_baseline_colab.ipynb`](notebooks/02_train_categorization_baseline_colab.ipynb) 到 Colab（CPU 运行时即可，无需 GPU），从上到下运行：

- **12 类标签体系（C01–C12）**：`C01` 新鲜水果、`C02` 新鲜蔬菜、`C03` 冷冻蔬菜、`C04` 零售肉禽水产及加工肉、`C05` 乳制品、鸡蛋与豆腐、`C06` 粮谷、烘焙与甜食、`C07` 面条与速食主餐、`C08` 果汁与饮用水、`C09` 调味品、涂抹酱与食用油、`C10` 现制肉禽水产菜肴、`C11` 现制主食、汤菜与套餐、`C12` 非食品生活用品。
- **数据源**：支持直接上传你们的 `.xlsx` / `.csv` 标注表（填入 `CUSTOM_LABELED_FILE_PATH`，尤其用于补充 `C10`/`C11` 现制菜肴与真实小票文本），同时支持通过 DuckDB 远程抽样 `openfoodfacts/product-database`（`C01`–`C09`、`C12`）、流式抽样 `McAuley-Lab/Amazon-Reviews-2023` 元数据，以及导出 `WildReceipt` 商品待标注 CSV。
- **模型对照组**：对比 **Lookup Baseline（精确查表）** 与 **Character n-gram TF-IDF (3-5) + Logistic Regression**（含带店名 / 不带店名消融），输出 12 类评估指标、混淆矩阵图、置信度阈值报告以及导出 ZIP。
- **离线构建与测试**：

```bash
python3 scripts/build_categorizer_notebook.py
python3 -m unittest tests/test_categorizer_baseline.py -v
```
