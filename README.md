# Snap-and-Track

CS 441 小票识别项目。LayoutLMv3 用于识别小票字段，DistilBERT 用于将商品行分到 12 个类别。两个模型均已在公开数据上完成微调。网页推理后端连接 PaddleOCR → LayoutLMv3 → 保守金额配对 → DistilBERT，返回可核对的预测；端到端效果仍需评估。

## Web frontend

英文单用户前端位于 [`frontend/`](frontend/README.md)，包括上传、核对编辑、消费统计和历史记录，不含模型介绍页。
运行：`cd frontend` → `npm ci` → `npm run dev`。
支持独立示例工作区、本地人工录入、真实识别、浏览器持久保存和已确认金额统计。真实识别需启动下方后端并设置前端环境变量。
需求分析、后端依赖和数据约定见 [`docs/frontend_requirements.md`](docs/frontend_requirements.md)。

## Web inference backend

安装、模型路径和接口说明见 [`docs/backend.md`](docs/backend.md)。已安装依赖后，在仓库根目录启动：

```powershell
.\.venv-backend\Scripts\python.exe -m uvicorn receipt_api:app --app-dir src --host 127.0.0.1 --port 8000
```

前端 `frontend/.env.local` 设置 `VITE_API_BASE_URL=http://127.0.0.1:8000` 后重启 Vite。后端负责真实预测；已编辑的历史记录仍保存在浏览器 IndexedDB，不需要独立数据库服务。本地 v1.1 分类器的类别边界差异会显示复核提示，原始预测保留。

网页现已对接分类分支的 N01–N12 新类别及品牌/店铺上下文后处理。旧历史记录保留原类别，统计分开展示。当前机器只有 v1.1 分类权重；v5/v7 分支中的实验报告不包含可运行权重，因此目前实际运行旧模型兼容模式。放入新的 safetensors 模型导出后可自动启用新版推理，具体路径和验收说明见 [`docs/backend.md`](docs/backend.md)。

本次接入的启动方式、手动验收和真实小票测试结果见 [`docs/web_handoff.md`](docs/web_handoff.md)。

## 文件位置

```text
Snap-and-Track/
├── notebooks/01_train_layoutlmv3_colab.ipynb  # 唯一的 Colab 训练入口
├── notebooks/03_paddleocr_layoutlmv3_colab.ipynb # 真实小票 OCR 与字段推理（自包含）
├── src/receipt_layoutlmv3.py                 # 数据转换、指标和推理代码
├── src/receipt_ocr.py                        # PDF/图片、PaddleOCR 词框、模型加载与结果导出
├── scripts/run_receipt_ocr.py                # 本地 OCR 推理入口
├── scripts/build_ocr_notebook.py             # 构建自包含 OCR notebook
├── requirements-ocr.txt                     # 固定版本 CPU OCR / Transformers 依赖
├── scripts/build_layoutlmv3_notebook.py      # 将源码嵌入训练 notebook
├── scripts/classification/                  # 商品分类的数据构建、重标、分词、训练和绘图
├── docs/item_labeling_guidelines.md          # C01–C12 标注规范
├── results/distilbert_items_v1/              # 首轮分类实验与标签审查
├── results/distilbert_items_v1_1/            # 新版分类实验、基线比较与曲线
├── tests/test_layoutlmv3_pipeline.py         # 离线检查
├── results/layoutlmv3_v3/                    # 已运行 notebook、真实指标和图表
├── docs/project_proposal.docx               # 项目 proposal
├── models/                                 # 本地模型 ZIP；权重不进入 Git
├── data/raw/                               # 后续原始小票；数据不进入 Git
├── archive/notebooks/                       # 原 v2/v3 notebook 副本，仅本地保留
└── data/testset.pdf                         # 本地自采小票 PDF，不进入 Git
```

## 真实小票：PaddleOCR → LayoutLMv3

上传 [`notebooks/03_paddleocr_layoutlmv3_colab.ipynb`](notebooks/03_paddleocr_layoutlmv3_colab.ipynb)
到新的 Colab T4 运行时。所有辅助代码已内嵌，不需要上传 Python 文件或推送这个分支。

自己的 PDF 和已训练模型 ZIP 需要从 Google Drive 读取；它们不在公开仓库中。默认路径如下，
也可以在 notebook 中把 `INPUT_PATH` 和 `MODEL_PATH` 改为已有文件的实际位置：

```text
MyDrive/Snap-and-Track/data/testset.pdf
MyDrive/Snap-and-Track/models/layoutlmv3_receipts_v3_model.zip
```

默认 `PAGE_NUMBERS=[1, 2, 3]`，检查前 3 页的连接；设为 `None` 处理全部页。
`OCR_ONLY=True` 时不加载 LayoutLMv3。OCR 模型在云端自动下载，OCR 运行在 CPU，
LayoutLMv3 使用 T4；不安装第二套 CUDA 依赖，也不重新训练模型。

处理流程：PDF 渲染或图片 EXIF 校正 → PaddleOCR 英文词级识别 → 相同图片/坐标输入 LayoutLMv3。
OCR 内部旋转、去畸变关闭，避免坐标与输入图不一致；需要时在输入阶段设置统一旋转。
默认使用 `PP-OCRv5_mobile_det` 和 `en_PP-OCRv5_mobile_rec`。OCR 分数按文字行继承给词，
与字段模型分数分开保存，二者均不等于已校准的正确率。
金额、日期等标点片段按 OCR 原文的空格边界重新组合；倾斜行的词框依据检测四边形重新映射，
修正 PaddleX 3.3 水平词框过扁的问题。原始词框仍保存在 JSON 中供核对。
溢出的词框与检测行取交集，裁剪记录在 `paddle_word_tokens[].geometry_adjustments` 并标记
`needs_review`。完全无交集或无法定位的词保存在 `rejected_words`，不伪造坐标、不送入字段模型。
字段预测和 CSV 同样保留待复核标记；非有限坐标、缺少词框或数组长度不匹配仍会报错。

结果目录包含：

- `run_manifest.json`：输入哈希、设置、版本、页码、精确重复图像记录及运行状态。
- `images/page_XXXX.png`：OCR 与字段模型共用的坐标基准图。
- `page_XXXX/ocr.json`、`ocr_boxes.png`：识别文字、像素词框、识别分数与标框图。
- `page_XXXX/fields.json`、`tokens.csv`、`field_boxes.png`：字段预测和归一化坐标。

`field_candidates` 仅合并同一 OCR 行中的相邻同标签词，不保证是最终交易字段，
不完成商品价格配对或消费分类。`ITEM_PRICE_UNSPECIFIED` 不能直接当成商品最终金额。
Notebook 最后提供结果 ZIP 下载，并可备份到 Drive；ZIP 不重复包含模型权重。
本地结果放在已忽略的 `runs/`，不自动提交真实小票内容。

本地运行（需要已有 PyTorch；推荐单独的 Python 环境）：

```powershell
python -m pip install -r requirements-ocr.txt
python scripts/run_receipt_ocr.py --input data/testset.pdf --model models/layoutlmv3_receipts_v3_model.zip --pages 1 --output runs/ocr_page1
# 只检查 OCR：
python scripts/run_receipt_ocr.py --input data/testset.pdf --ocr-only --pages 1 --output runs/ocr_only_page1
# 从已中断的目录续跑：新目录中保留已完成页，只计算剩余页。
python scripts/run_receipt_ocr.py --input data/testset.pdf --model models/layoutlmv3_receipts_v3_model.zip --resume-from runs/previous_run
# 处理已整理的完整图片目录：
python scripts/run_receipt_ocr.py --input data/images --model models/layoutlmv3_receipts_v3_model.zip --layout-device cpu --output runs/ocr_full_images
```

输出目录必须是新的，防止覆盖已有实验。遇到错误会保留失败清单并明确报错；空白/未识别页记为 `no_text`，不编造结果。
续跑会校验输入哈希、OCR 设置、图像参数、字段模型权重及已保存页的文件；旧目录不变。
图片目录按文件名排序，只读取当前层的 JPG/PNG 等支持格式；清单记录每张图片的原文件名、哈希及对应页号。
图片目录的续跑会校验完整文件名和内容清单；增删、重命名或修改图片后必须开始新的运行。
Colab notebook 默认运行完整 154 张图片：上传 `receipt_images_154.zip`（内部为 `images/*.jpg`）到
`MyDrive/Snap-and-Track/data/`，上传模型包到 `MyDrive/Snap-and-Track/models/`，然后依次运行 notebook。
`PAGE_NUMBERS=None`、`OCR_ONLY=False` 已设好。图片会解压到 Colab 本地，每页结果保存在 Drive 的新 `runs/` 目录。
完成后下载最后一节生成的 `*_results.zip`，并保存带运行输出的 `.ipynb`；中断时可将 `RESUME_FROM` 指向 Drive 上的旧运行目录续跑。
若 Colab 报 `No module named 'langchain.docstore'`，运行 `%pip uninstall -y langchain langchain-community`，
然后重启会话并从第 1 节重新运行。PaddleX 3.3.2 的可选检索模块使用旧版 LangChain 接口，
本 OCR 流程不需要这两个包；notebook 安装单元格已加入此处理，并在读取数据前检查 PaddleOCR 导入。
省略 `--pages` 时续跑全部页。Notebook 中对应设置是 `RESUME_FROM`。不同处理版本的复用记录逐页保存。
`complete` 表示全部所选页处理完毕，`needs_review` 页仍需人工检查；二者不等于评估通过。
开发与最终测试小票应事先分开，最终测试结果不能用于调参。以上输出是预测，不是 ground truth 或最终评估分数。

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

当前自采 PDF 位于本地 `data/testset.pdf`，后续原始照片可放 `data/raw/`。
训练 notebook 不读取这份 PDF；OCR notebook 专门处理这些真实图片。
旧版本中的原始文件是否仍在 Git 历史中与当前忽略规则不同，本次不改写提交历史。

## 修改与检查

修改 `src/receipt_layoutlmv3.py` 或构建脚本后，在仓库根目录运行：

```bash
python scripts/build_layoutlmv3_notebook.py
python scripts/build_ocr_notebook.py
python -m pytest tests/test_layoutlmv3_pipeline.py -q -p no:cacheprovider
python -m pytest tests/test_receipt_ocr.py -q -p no:cacheprovider
```

两个构建脚本分别更新训练和 OCR 入口，不覆盖 `results/` 中的已完成运行。测试使用合成数据、小词表和随机初始化的极小模型，
不下载训练数据或预训练权重。OCR 自动化测试验证 PDF 方向、词框对齐、空白页、ZIP 校验和推理连接，使用替身 OCR，不下载权重。
真实引擎检查需单独运行。Web 层的金额配对与分类器连接见 `src/receipt_service.py`；下一阶段评估自采小票的端到端效果。
