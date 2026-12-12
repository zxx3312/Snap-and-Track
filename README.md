# Snap-and-Track

CS 441 小票识别项目。LayoutLMv3 用于识别小票字段，DistilBERT 用于将商品行分到 12 个类别。两个模型均已在公开数据上完成微调。真实 OCR 接入、商品与金额配对及自采小票评估仍待完成。

## 文件位置

```text
Snap-and-Track/
├── notebooks/01_train_layoutlmv3_colab.ipynb  # 唯一的 Colab 训练入口
├── src/receipt_layoutlmv3.py                 # 数据转换、指标和推理代码
├── scripts/build_layoutlmv3_notebook.py      # 将源码嵌入训练 notebook
├── scripts/classification/                  # 商品分类的数据构建、重标、分词、训练和绘图
├── docs/item_labeling_guidelines.md          # C01–C12 标注规范
├── results/distilbert_items_v1/              # 首轮分类实验与标签审查
├── results/distilbert_items_v1_1/            # 新版分类实验、基线比较与曲线
├── tests/test_layoutlmv3_pipeline.py         # 离线检查
├── results/layoutlmv3_v3/                    # 已运行 notebook、真实指标和图表
├── docs/project_proposal.docx               # 项目 proposal
├── models/                                 # 本地模型 ZIP；权重不进入 Git
├── data/images/                            # 154 张统一 JPG：103 张拍摄裁剪图 + 51 张 PDF 小票图
├── data/raw/testdata/                       # 原始 HEIC 照片
├── data/testset.pdf                         # 原始小票 PDF，52 页
├── data/metadata/                           # 图片来源、裁剪坐标与重复页映射
└── archive/notebooks/                       # 原 v2/v3 notebook 副本，仅本地保留
```

## DistilBERT 商品分类

最终版本是 **v12**：DistilBERT 读取商品名和店名，再用价格、品牌词典和小票上下文修正结果。类别为 N01–N12，定义见 [label_scheme_v4.md](docs/label_scheme_v4.md)。

| 452 条真实小票商品，输入为商品名 + 店名 | 准确率 | Macro-F1 |
| --- | ---: | ---: |
| 基线：TF-IDF + 逻辑回归 | 64.2% | 0.574 |
| v12（仅模型，3 个种子平均） | 71.5% | 0.668 |
| **v12（加修正，3 个种子平均）** | **75.3%** | **0.706** |
| 对照：v12（加修正）去掉店名 | 72.5% | 0.703 |

测试用的商品行经过人工整理，所以这不是端到端成绩；版本选择参考了测试结果，数字略偏乐观。

- 实验过程、数据来源、限制和复现命令：[experiment_summary.md](docs/experiment_summary.md)
- 怎样接入网页后端：[backend_design.md](docs/backend_design.md)
- 早期版本 v1、v1.1 使用旧类别 C01–C12，结果保留在 `results/` 中。

## 在 Colab 训练 LayoutLMv3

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

自采数据统一使用 `data/images/`，图片来源和处理方式见 [数据说明](data/README.md)。
原始 HEIC 和 PDF 保留用于追溯；PDF 中完全重复的第 51、52 页共享一张 JPG。
训练 notebook 不读取这些自采数据，也不使用公开 benchmark test split 作为最终测试集。

## 修改与检查

修改 `src/receipt_layoutlmv3.py` 或构建脚本后，在仓库根目录运行：

```bash
python scripts/build_layoutlmv3_notebook.py
python -m pytest tests/test_layoutlmv3_pipeline.py -q -p no:cacheprovider
```

构建只更新唯一训练入口，不覆盖 `results/` 中的已完成运行。测试使用合成数据、小词表和随机初始化的极小模型，
不下载训练数据或预训练权重。下一阶段先验证真实 OCR 到字段预测的流程，再完成商品金额配对和自采数据评估。
