"""Build a self-contained notebook; generation never downloads data/weights."""
from pathlib import Path
import textwrap
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(textwrap.dedent(text).strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(textwrap.dedent(text).strip()))


md("""
# Snap-and-Track：LayoutLMv3 小票字段提取训练 v3（Colab T4）

**只需上传本 notebook，不需要上传仓库里的 Python 文件。** 数据、预训练权重均在 Colab 下载。

**v3 已集成修复：WildReceipt 尺寸元数据、CORD 图片字典解码、CORD `sub_total.*` 标签映射。**
图像转换前会预检全部训练/验证标注的类别，保存实际标签与映射表；已知的 30 类均有明确处理。
运行过程中不会要求上传 `.py`、数据、权重或补丁文件。所有辅助代码都内嵌在 notebook 中。

1. Colab 菜单选择 **运行时 → 更改运行时类型 → T4 GPU**，使用新的运行时。
2. 从上到下运行。默认 `SMOKE_TEST=False`：完整公开数据训练，最多 5 个 epoch，验证不再改善时提前停止。
3. 最后的单元会生成并提供 ZIP 下载，里面有模型、processor/tokenizer、标签说明、验证结果和推理函数。
4. 推荐打开可选的 Google Drive 保存，以免断线丢失 checkpoint。ZIP 较大，下载时请保留页面。

公开资源无需 HF_TOKEN；如果出现缺少 token 的黄色提示，它不是错误。网络限流与鉴权错误需另行判断。

**本阶段训练任务**：给 OCR 文字标注 `ITEM_NAME`、`TOTAL` 等字段。这里的字段标签不是 DistilBERT 的 12 个消费类别。
这是公开数据上的初始模型，不包括商品/价格关联、货币解析、DistilBERT 或完整应用。

**训练输入采用公开数据提供的人工文字和位置框**，`apply_ocr=False`；不重复跑 PaddleOCR。
因此这里的验证指标是 **given-text/boxes 条件下的字段识别**，不是“照片 → PaddleOCR → 最终记录”的成绩。
后续应在你们自采开发集上对齐真实 OCR 并适配，冻结后再评估独立的自采测试集。
本 notebook 不读取你们仓库中的 `testset.pdf`，不使用公开 benchmark 的 test split 作为最终测试。

模型训练时间受 Colab GPU、网络、小票长度和提前停止影响，不预先保证具体时长。
""")

md("""
## 1. 安装固定版本依赖

保留 Colab 自带的 CUDA/PyTorch，不重装 GPU 驱动。只在新运行时执行一次；如果 Colab 要求重启，重启后从下一节继续。
这里固定 Transformers 4.57.3 的 API，避免未来最新版破坏 notebook。没有 W&B 登录要求。
""")
code('''
import os
os.environ["USE_TF"] = "0"
os.environ["USE_FLAX"] = "0"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["WANDB_DISABLED"] = "true"
%pip install -q "transformers==4.57.3" "datasets==4.4.1" "accelerate==1.12.0" "scikit-learn==1.7.2" "Pillow==11.3.0" "matplotlib>=3.9,<4" "requests>=2.32,<3" "tqdm>=4.67,<5"
''')

md("""
## 2. 配置（通常只需改 Drive 开关）

- `USE_WILDRECEIPT=True` 和 `USE_CORD=True`：默认使用 proposal 的两个公开训练来源。
- WildReceipt 仅从 `train.txt` 划分 90% 训练 / 10% 验证。CORD 使用官方 train / validation。
- `SMOKE_TEST=True` 仅供调试，限制到 32 张训练、8 张验证及 10 步；不能把它当正式模型。
- T4 默认 batch size 1、梯度累积 16、FP16。不启用此模型版本不支持的 gradient checkpointing 开关。
- 长小票窗口为 512 个 text tokens、重叠 128；不直接截断尾部。
- 断线后若保存到了 Drive：保留相同 `RUN_NAME`，设 `RESUME_FROM_CHECKPOINT=True`，重新从头运行。
- 想重做独立实验请改 `RUN_NAME`，避免覆盖或混用旧结果。
""")
code('''
from pathlib import Path
import gc, json, shutil, sys, platform, importlib.metadata, subprocess
import numpy as np
import pandas as pd
import torch
import transformers
from transformers import (
    AutoProcessor, LayoutLMv3ForTokenClassification,
    TrainingArguments, Trainer, EarlyStoppingCallback,
    default_data_collator, set_seed,
)
from transformers.trainer_utils import get_last_checkpoint

assert transformers.__version__ == "4.57.3", "请重启 Colab 运行时，再从本单元运行。"
assert torch.cuda.is_available(), "请先在 Colab 的运行时类型里选择 T4 GPU。"
print("GPU:", torch.cuda.get_device_name(0))
print("VRAM (GiB):", round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1))
print("Python / torch:", platform.python_version(), torch.__version__)
print("Notebook version: v3 — geometry, image decoding, and full CORD label preflight")

USE_GOOGLE_DRIVE = False
USE_WILDRECEIPT = True
USE_CORD = True
SMOKE_TEST = False
RESUME_FROM_CHECKPOINT = False
RUN_NAME = "layoutlmv3_receipts_v3"  # 新实验请更换名字
SEED = 42
MODEL_NAME = "microsoft/layoutlmv3-base"
MODEL_REVISION = None  # 首次运行解析为精确 commit 并保存
CORD_REVISION = None
MAX_LENGTH = 512
STRIDE = 128
TRAIN_BATCH_SIZE = 1
GRADIENT_ACCUMULATION = 16
EPOCHS = 5
LEARNING_RATE = 3e-5

WORK_DIR = Path("/content/snap_and_track")
WORK_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR = WORK_DIR / "data"
if USE_GOOGLE_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
    SAVE_ROOT = Path("/content/drive/MyDrive/Snap-and-Track")
else:
    SAVE_ROOT = WORK_DIR / "runs"
RUN_DIR = SAVE_ROOT / (RUN_NAME + ("_SMOKE_ONLY" if SMOKE_TEST else ""))
CHECKPOINT_DIR = RUN_DIR / "checkpoints"
REPORT_DIR = RUN_DIR / "reports"
EXPORT_DIR = RUN_DIR / "model_export"
for directory in (RUN_DIR, CHECKPOINT_DIR, REPORT_DIR):
    directory.mkdir(parents=True, exist_ok=True)

last_checkpoint = get_last_checkpoint(str(CHECKPOINT_DIR))
if last_checkpoint and not RESUME_FROM_CHECKPOINT:
    raise RuntimeError("此 RUN_NAME 已有 checkpoint。续训请打开 RESUME_FROM_CHECKPOINT；新实验请换 RUN_NAME。")
if RESUME_FROM_CHECKPOINT and not last_checkpoint:
    raise RuntimeError("没有找到 checkpoint；请检查 Drive / RUN_NAME，或关闭续训开关。")

requested_config = dict(
    seed=SEED, model_name=MODEL_NAME, use_wild=USE_WILDRECEIPT, use_cord=USE_CORD,
    smoke_test=SMOKE_TEST, max_length=MAX_LENGTH, stride=STRIDE,
    batch_size=TRAIN_BATCH_SIZE, gradient_accumulation=GRADIENT_ACCUMULATION,
    epochs=EPOCHS, learning_rate=LEARNING_RATE,
)
previous_config = None
if RESUME_FROM_CHECKPOINT:
    previous_config = json.loads((REPORT_DIR / "run_config.json").read_text())
    if previous_config["requested"] != requested_config:
        raise ValueError("续训配置与原运行不同；恢复原配置，或使用新的 RUN_NAME。")
    MODEL_REVISION = previous_config["model_revision"]
    CORD_REVISION = previous_config.get("cord_revision")
set_seed(SEED)
print("运行目录:", RUN_DIR)
''')

md("""
## 3. 写入独立工具模块

此单元包含 notebook 所需的全部数据转换、窗口和推理代码；无需外部仓库文件。
之后它也会进入模型 ZIP，便于在项目中加载训练好的模型。
""")
helper_source = (ROOT / "src" / "receipt_layoutlmv3.py").read_text(encoding="utf-8")
cells.append(nbf.v4.new_code_cell("%%writefile /content/receipt_layoutlmv3.py\n" + helper_source))
code('''
if "/content" not in sys.path:
    sys.path.insert(0, "/content")
import importlib
import receipt_layoutlmv3
importlib.reload(receipt_layoutlmv3)  # 重跑第 3 节时使用刚写出的新版本，避免导入缓存
from receipt_layoutlmv3 import (
    LABELS, LABEL2ID, ID2LABEL, WILD_MAP, CORD_MAP, CORD_ALIASES,
    load_public_data, unique_receipts, ReceiptWindows,
    tagging_metrics, merge_window_predictions, predict_ocr_words,
    dump_json, file_sha256, decode_receipt_image,
)
print("字段类别数（含 O）:", len(LABELS))
display(pd.DataFrame({"label_id": range(len(LABELS)), "field_label": LABELS}))

# 下载真实数据前验证 CORD 的 {bytes, path} 图片存储可以解码。
from io import BytesIO
from PIL import Image
buffer = BytesIO()
Image.new("RGB", (16, 24), "white").save(buffer, format="PNG")
decoded = decode_receipt_image({"bytes": buffer.getvalue(), "path": "not_a_local_file.png"})
assert decoded.size == (16, 24) and decoded.mode == "RGB"
decoded.close()
print("CORD Parquet 图片字典解码自检通过。")
''')

md("""
## 4. 云端下载、转换和去重

**标签语义：**

| 原标注 | 训练标签 | 注意 |
|---|---|---|
| WildReceipt `Prod_price_value` | `ITEM_PRICE_UNSPECIFIED` | 原数据未明确单价/整行金额，不能假装统一成整行金额 |
| CORD `menu.unitprice` / `menu.price` | `UNIT_PRICE` / `LINE_AMOUNT` | 保留价格语义区别 |
| CORD `menu.itemsubtotal` | `ITEM_NET_AMOUNT` | 折扣后金额与原行金额分开 |
| CORD discount 字段 | `*_DISCOUNT_UNSPECIFIED` | 保留原信息，不在此假设正负号或折扣数额含义 |
| CORD submenu 字段 | `SUBITEM_*` | 保留子项目，避免混成重复主商品 |
| 未知 / Ignore / 含糊的 Others | `-100` | 不参与损失或指标，不能误当 O |

CORD 公开版没有完整的 store/date 标注，不会为其凭空生成店名/日期标签。
CORD 含印尼小票，与目标美国英语小票有域差异。WildReceipt 的多词框被拆成词时沿用原框，
这是区域框的近似，代码不会伪造精确词框。位置排序只使用框，不使用人工 item/group 信息。

下载可能需要几分钟及数 GB 云端磁盘。WildReceipt 压缩包自带 test.txt，但代码从不读取它。
精确图像重复会被移除，优先保留验证集；近似照片不由此自动保证去重。

WildReceipt 的尺寸元数据可能与实际图片不同。代码以解码图片的尺寸归一化原始像素框，
记录差异，不因尺寸不等就中止，也不推测旋转或缩放。仅允许很小的边界裁剪；
明显越界或无效的框会使该公开训练样本进入审计隔离列表。隔离超过 5% 时暂停，要求先检查数据。
审计保存在 `data/wildreceipt_geometry_audit.json`，并随报告导出。

CORD 的 Parquet 图片可能是 PIL 对象，也可能是 `{"bytes": ..., "path": ...}` 字典。
这里显式解码内嵌图片字节，兼容这两种返回方式，并保留与标注一致的原始像素方向。
已下载的 Parquet 和完整的图片缓存会在同一运行时中复用。

实际标签使用 `sub_total.subtotal_price` 等名称；映射也兼容文档里的 `subtotal.*` 拼法。
`menu.sub_nm` 与层级式 `menu.sub.nm` 会归一到相同的子商品字段。解码图片前先扫描全部
train / validation 的文字标注，保存 `cord_schema_audit.json`，一次检查所有标签。
未知类别不会被自动猜成 O；如果数据源未来增加类别，预检会一次列出全部缺失映射。
""")
code('''
train_records, val_records, provenance = load_public_data(
    DATA_DIR, seed=SEED, use_wild=USE_WILDRECEIPT, use_cord=USE_CORD,
    cord_revision=CORD_REVISION,
)
train_records, val_records, duplicate_audit = unique_receipts(train_records, val_records)
assert not ({r["id"] for r in train_records} & {r["id"] for r in val_records})
assert not ({r["image_sha256"] for r in train_records} & {r["image_sha256"] for r in val_records})
if SMOKE_TEST:
    import random
    rng = random.Random(SEED)
    train_records = rng.sample(train_records, min(32, len(train_records)))
    val_records = rng.sample(val_records, min(8, len(val_records)))

dump_json(REPORT_DIR / "data_provenance.json", provenance)
if "wildreceipt" in provenance:
    dump_json(REPORT_DIR / "wildreceipt_geometry_audit.json", provenance["wildreceipt"]["geometry_audit"])
if "cord" in provenance:
    dump_json(REPORT_DIR / "cord_schema_audit.json", provenance["cord"]["schema_audit"])
dump_json(REPORT_DIR / "duplicate_audit.json", duplicate_audit)
dump_json(REPORT_DIR / "label_schema.json", {
    "id2label": ID2LABEL, "wildreceipt": WILD_MAP, "cord": CORD_MAP, "cord_aliases": CORD_ALIASES,
    "ignore_index": -100, "scheme": "field labels, not BIO/entity relations",
    "input_mode": "dataset-provided transcription and boxes; not PaddleOCR predictions",
})
manifest = {split: [{"id": r["id"], "source": r["source"], "image_sha256": r["image_sha256"]}
                    for r in records]
            for split, records in (("train", train_records), ("validation", val_records))}
if RESUME_FROM_CHECKPOINT:
    previous_manifest = json.loads((REPORT_DIR / "split_manifest.json").read_text())
    assert previous_manifest == manifest, "续训数据划分变化，请使用新的 RUN_NAME。"
dump_json(REPORT_DIR / "split_manifest.json", manifest)

from collections import Counter
coverage_rows = []
for split, records in (("train", train_records), ("validation", val_records)):
    print(split, "receipts:", len(records), "sources:", dict(Counter(r["source"] for r in records)))
    for source in sorted({r["source"] for r in records}):
        counts = Counter(label for r in records if r["source"] == source for label in r["labels"])
        for label in [-100] + list(range(len(LABELS))):
            coverage_rows.append({"split": split, "source": source,
                                  "label": "IGNORED" if label == -100 else ID2LABEL[label],
                                  "word_count": counts[label]})
coverage = pd.DataFrame(coverage_rows)
coverage.to_csv(REPORT_DIR / "label_coverage.csv", index=False)
display(coverage.pivot_table(index="label", columns=["split", "source"], values="word_count", fill_value=0))
train_counts = Counter(label for r in train_records for label in r["labels"])
print("本次训练没有正例的字段:", [name for i, name in ID2LABEL.items() if i and not train_counts[i]])
print("精确重复移除数:", len(duplicate_audit))
''')

md("""
## 5. 查看训练标注，检查框和标签

先检查下面的叠加图及文字表。颜色只区分字段，不表示预测。
这一步用于发现坐标或映射错误；如有问题应先修复再训练。
""")
code('''
from PIL import Image, ImageDraw
import matplotlib.pyplot as plt

def show_record(record, predicted=None, max_side=1100):
    with Image.open(record["image_path"]) as source_image:
        image = source_image.convert("RGB")
    image.thumbnail((max_side, max_side))
    draw = ImageDraw.Draw(image)
    width, height = image.size
    labels = record["labels"] if predicted is None else predicted
    colors = plt.get_cmap("tab20")
    seen = set()
    for box, label in zip(record["boxes"], labels):
        if label <= 0 or (tuple(box), label) in seen:
            continue
        seen.add((tuple(box), label))
        xy = [box[0] * width / 1000, box[1] * height / 1000,
              box[2] * width / 1000, box[3] * height / 1000]
        color = tuple(int(v * 255) for v in colors(label % 20)[:3])
        draw.rectangle(xy, outline=color, width=2)
        draw.text((xy[0], max(0, xy[1] - 10)), ID2LABEL[label], fill=color)
    display(image)

for source in sorted({r["source"] for r in train_records}):
    example = next(r for r in train_records if r["source"] == source)
    print(example["id"])
    show_record(example)
    display(pd.DataFrame({"word": example["words"], "box": example["boxes"],
                          "label": [ID2LABEL.get(i, "IGNORED") for i in example["labels"]]}).head(35))
''')

md("""
## 6. 加载预训练模型并建立长小票窗口

下载的是预训练 base 模型；新字段分类头随机初始化的提示是正常现象。
窗口按全局词 ID 合并，同一个词只在一个拥有最多上下文的窗口参与损失和计分。
重复购买保留不同 ID，不按文字去重。词被切到窗口边界时，其后半段不会被误标为新词。
""")
code('''
from huggingface_hub import HfApi
MODEL_REVISION = HfApi().model_info(MODEL_NAME, revision=MODEL_REVISION).sha
processor = AutoProcessor.from_pretrained(MODEL_NAME, revision=MODEL_REVISION, apply_ocr=False)
model = LayoutLMv3ForTokenClassification.from_pretrained(
    MODEL_NAME, revision=MODEL_REVISION, num_labels=len(LABELS),
    id2label=ID2LABEL, label2id=LABEL2ID, use_safetensors=True,
)
model.to("cuda")
train_dataset = ReceiptWindows(train_records, processor, MAX_LENGTH, STRIDE, training=True)
val_dataset = ReceiptWindows(val_records, processor, MAX_LENGTH, STRIDE, training=False)
print("训练 / 验证窗口数:", len(train_dataset), len(val_dataset))
print("训练中丢弃无监督窗口数:", train_dataset.dropped_unlabeled_windows)
assert sum(sum(y != -100 for y in w["labels"]) for w in val_dataset.windows) == sum(
    sum(y != -100 for y in r["labels"]) for r in val_records
), "验证词不能因窗口重叠重复计分"

run_config = {
    "requested": requested_config,
    "model_revision": MODEL_REVISION,
    "cord_revision": provenance.get("cord", {}).get("revision"),
    "gpu": torch.cuda.get_device_name(0), "torch": torch.__version__,
    "transformers": transformers.__version__,
    "checkpoint_selection": "public-validation field_micro_f1; NOT receipt item-F1",
    "training_receipts": len(train_records), "validation_receipts": len(val_records),
    "train_windows": len(train_dataset), "validation_windows": len(val_dataset),
}
dump_json(REPORT_DIR / "run_config.json", run_config)
(REPORT_DIR / "pip_freeze.txt").write_text(
    subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True), encoding="utf-8"
)

# 先做一次前向/反向检查，不更新权重。
batch = {k: v.to("cuda") for k, v in default_data_collator([train_dataset[0]]).items()}
model.train()
with torch.autocast(device_type="cuda", dtype=torch.float16):
    check_loss = model(**batch).loss
assert torch.isfinite(check_loss), "非有限 loss，先检查训练标签和输入"
check_loss.backward()
print("前向/反向通过，初始 loss:", float(check_loss.detach()))
model.zero_grad(set_to_none=True)
del batch, check_loss
gc.collect()
torch.cuda.empty_cache()
set_seed(SEED)
''')

md("""
## 7. 训练并选择公开验证集上最好的 checkpoint

选模指标为 **field micro-F1（排除 O 标签，忽略 -100）**。这是词级字段分类指标，
**不是 proposal 中按“商品名＋精确金额”匹配的 item F1**。公开训练阶段先用此指标，
后续自采开发集适配应增加 item 解码与 item-F1 选模。

FP16＋batch 1 适合 T4 的内存预算。如果仍 OOM，先重启释放旧模型；再把 `MAX_LENGTH=384, STRIDE=96`
并换一个 RUN_NAME 重新建立窗口。不要只把梯度累积调大来试图解决单批次 OOM。
""")
code('''
def compute_metrics(evaluation):
    return tagging_metrics(evaluation.predictions, evaluation.label_ids)

def compact_logits(logits, labels):
    if isinstance(logits, tuple):
        logits = logits[0]
    return logits.argmax(dim=-1)  # 不在 CPU 累积所有浮点 logits

class ReceiptTrainer(Trainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        # 验证时保留全未知窗口用于完整推理，防止 all -100 的 CE 产生 NaN。
        if "labels" in inputs and not (inputs["labels"] != -100).any():
            outputs = model(**{k: v for k, v in inputs.items() if k != "labels"})
            loss = outputs.logits.sum() * 0.0
            return (loss, outputs) if return_outputs else loss
        return super().compute_loss(model, inputs, return_outputs=return_outputs,
                                    num_items_in_batch=num_items_in_batch)

arguments = TrainingArguments(
    output_dir=str(CHECKPOINT_DIR),
    num_train_epochs=1 if SMOKE_TEST else EPOCHS,
    max_steps=10 if SMOKE_TEST else -1,
    per_device_train_batch_size=TRAIN_BATCH_SIZE,
    per_device_eval_batch_size=1,
    gradient_accumulation_steps=GRADIENT_ACCUMULATION,
    learning_rate=LEARNING_RATE, weight_decay=0.01,
    warmup_ratio=0.1, lr_scheduler_type="linear", max_grad_norm=1.0,
    optim="adamw_torch", fp16=True, bf16=False,
    gradient_checkpointing=False,
    eval_strategy="epoch", save_strategy="epoch", logging_steps=10 if SMOKE_TEST else 25,
    save_total_limit=2, save_safetensors=True,
    load_best_model_at_end=True,
    metric_for_best_model="field_micro_f1", greater_is_better=True,
    dataloader_num_workers=0, dataloader_pin_memory=True,
    eval_accumulation_steps=16, report_to="none",
    seed=SEED, data_seed=SEED,
)
trainer = ReceiptTrainer(
    model=model, args=arguments,
    train_dataset=train_dataset, eval_dataset=val_dataset,
    data_collator=default_data_collator, processing_class=processor,
    compute_metrics=compute_metrics, preprocess_logits_for_metrics=compact_logits,
    callbacks=[] if SMOKE_TEST else [EarlyStoppingCallback(early_stopping_patience=2)],
)
train_result = trainer.train(resume_from_checkpoint=last_checkpoint if RESUME_FROM_CHECKPOINT else None)
trainer.save_state()
dump_json(REPORT_DIR / "training_metrics.json", train_result.metrics)
dump_json(REPORT_DIR / "training_log.json", trainer.state.log_history)
print("Best checkpoint:", trainer.state.best_model_checkpoint)
print("Best public-validation field micro-F1:", trainer.state.best_metric)
''')

md("""
## 8. 验证结果、按来源分析和窗口合并

每个原始词只计分一次。报告包括各字段支持数、precision/recall/F1、混淆矩阵，以及 WildReceipt/CORD 分开统计。
`field_macro_f1_fixed_schema` 包含所有非 O 字段，无正例字段按 0 计；请同时看支持数。
这不是 12 类消费分类，也不是完整项目的最终测试。不要拿这里的数替代自采评估。
""")
code('''
from sklearn.metrics import classification_report, confusion_matrix
prediction = trainer.predict(val_dataset, metric_key_prefix="public_validation")
dump_json(REPORT_DIR / "public_validation_metrics.json", prediction.metrics)
merged = merge_window_predictions(val_dataset, prediction.predictions)

flat_true, flat_pred, records_output = [], [], []
for record, predicted in zip(val_records, merged):
    flat_true.extend(record["labels"])
    flat_pred.extend(predicted)
    records_output.append({"id": record["id"], "source": record["source"],
                           "words": record["words"], "boxes": record["boxes"],
                           "true_labels": [ID2LABEL.get(y, "IGNORED") for y in record["labels"]],
                           "predicted_labels": [ID2LABEL[y] for y in predicted]})
dump_json(REPORT_DIR / "public_validation_word_predictions.json", records_output)
flat_true, flat_pred = np.array(flat_true), np.array(flat_pred)
valid = flat_true != -100
report = classification_report(flat_true[valid], flat_pred[valid], labels=list(range(len(LABELS))),
                               target_names=LABELS, output_dict=True, zero_division=0)
field_report = pd.DataFrame(report).T
field_report.to_csv(REPORT_DIR / "public_validation_per_field.csv")
display(field_report)

source_metrics = {}
for source in sorted({r["source"] for r in val_records}):
    truth, predicted = [], []
    for record, labels in zip(val_records, merged):
        if record["source"] == source:
            truth.extend(record["labels"])
            predicted.extend(labels)
    source_metrics[source] = tagging_metrics(predicted, truth)
dump_json(REPORT_DIR / "public_validation_by_source.json", source_metrics)
display(pd.DataFrame(source_metrics).T)

matrix = confusion_matrix(flat_true[valid], flat_pred[valid], labels=list(range(len(LABELS))))
pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_csv(REPORT_DIR / "confusion_counts.csv")
normalized = matrix / np.maximum(matrix.sum(axis=1, keepdims=True), 1)
fig, ax = plt.subplots(figsize=(12, 10))
heat = ax.imshow(normalized, vmin=0, vmax=1, cmap="Blues")
ax.set_xticks(range(len(LABELS)), LABELS, rotation=90)
ax.set_yticks(range(len(LABELS)), LABELS)
ax.set_xlabel("Predicted field")
ax.set_ylabel("True field")
ax.set_title("Public validation / annotated words and boxes / row-normalized")
fig.colorbar(heat, ax=ax)
fig.tight_layout()
fig.savefig(REPORT_DIR / "public_validation_confusion.png", dpi=160)
plt.show()

logs = trainer.state.log_history
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
loss_logs = [row for row in logs if "loss" in row]
eval_logs = [row for row in logs if "eval_field_micro_f1" in row]
axes[0].plot([r["step"] for r in loss_logs], [r["loss"] for r in loss_logs], marker=".")
axes[0].set(xlabel="Optimizer step", ylabel="Training loss")
axes[1].plot([r["step"] for r in eval_logs], [r["eval_field_micro_f1"] for r in eval_logs], marker="o")
axes[1].set(xlabel="Optimizer step", ylabel="Public-validation field micro-F1", ylim=(0, 1))
fig.tight_layout()
fig.savefig(REPORT_DIR / "training_curves.png", dpi=160)
plt.show()
''')

md("""
## 9. 看一张公开验证小票的实际预测

下面用的是数据集文字/框，不是现场 OCR；用于检查字段预测。这里只显示前 80 个词，
完整预测保存在报告 JSON 中，不会因显示长度限制而删掉长小票尾部。
""")
code('''
example_index = 0
example = val_records[example_index]
show_record(example, merged[example_index])
display(pd.DataFrame({
    "word": example["words"],
    "true": [ID2LABEL.get(i, "IGNORED") for i in example["labels"]],
    "predicted": [ID2LABEL[i] for i in merged[example_index]],
}).head(80))
''')

md("""
## 10. 导出最佳模型、processor 和可复用推理函数

ZIP 中的 `model/` 可直接 `from_pretrained(本地目录)` 加载，包含 safetensors、config、词表和预处理配置。
`receipt_layoutlmv3.py` 提供 `predict_ocr_words`，输入图片以及同一坐标系的 OCR 文字/框。
输出是带字段、框和置信度的词；商品金额配对和 DistilBERT 分类还要在下一阶段实现。
""")
code('''
MODEL_DIR = EXPORT_DIR / "model"
MODEL_DIR.mkdir(parents=True, exist_ok=True)
trainer.save_model(str(MODEL_DIR))  # load_best_model_at_end=True，因此是验证集最优模型
processor.save_pretrained(str(MODEL_DIR))
shutil.copy2("/content/receipt_layoutlmv3.py", EXPORT_DIR / "receipt_layoutlmv3.py")
shutil.copytree(REPORT_DIR, EXPORT_DIR / "reports", dirs_exist_ok=True)
dump_json(EXPORT_DIR / "model_manifest.json", {
    "task": "receipt word/region field tagging",
    "smoke_test_only": SMOKE_TEST,
    "model_name": MODEL_NAME, "model_revision": MODEL_REVISION,
    "best_checkpoint": trainer.state.best_model_checkpoint,
    "best_public_validation_field_micro_f1": trainer.state.best_metric,
    "labels": LABELS, "max_length": MAX_LENGTH, "stride": STRIDE,
    "weights_sha256": file_sha256(MODEL_DIR / "model.safetensors"),
    "not_included": ["OCR engine", "item-price association", "expense classifier", "final test results"],
})
requirements = "\\n".join([
    "transformers==4.57.3", "torch>=2.6", "numpy>=1.26", "Pillow==11.3.0",
    "# Install the correct CPU/CUDA torch build for your machine.",
]) + "\\n"
(EXPORT_DIR / "requirements_inference.txt").write_text(requirements, encoding="utf-8")
source_notes = """Data and pretrained-model attribution:
WildReceipt / OpenMMLab: https://mmocr.readthedocs.io/en/stable/user_guides/data_prepare/kie.html
CORD: https://github.com/clovaai/cord (CC-BY-4.0)
CORD v2: https://huggingface.co/datasets/naver-clova-ix/cord-v2
LayoutLMv3: https://huggingface.co/microsoft/layoutlmv3-base (model card: CC-BY-NC-SA-4.0)
HF implementation: https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/layoutlmv3

This export is a field tagger trained using annotated words and boxes.
It is not an end-to-end OCR or item extraction evaluation.
WildReceipt product prices retain unspecified semantics.
No claim is made that public-data metrics generalize to the team's own receipts.
"""
(EXPORT_DIR / "SOURCES_AND_SCOPE.txt").write_text(source_notes, encoding="utf-8")

# 确认导出模型可离线重新加载；不发起新的模型下载。
reloaded_processor = AutoProcessor.from_pretrained(MODEL_DIR, apply_ocr=False, local_files_only=True)
reloaded_model = LayoutLMv3ForTokenClassification.from_pretrained(
    MODEL_DIR, local_files_only=True, use_safetensors=True
)
assert reloaded_model.config.id2label == model.config.id2label
assert not reloaded_processor.image_processor.apply_ocr
for key, value in model.classifier.state_dict().items():
    assert torch.equal(value.detach().cpu(), reloaded_model.classifier.state_dict()[key])
del reloaded_model, reloaded_processor
gc.collect()
print("离线重新加载检查通过:", MODEL_DIR)
''')

md("""
## 11. 下载 ZIP

模型下载完成后保留原 ZIP。没有开启 Drive 时，Colab 断线可能丢失 `/content` 下的文件。
如果浏览器未自动开始下载，可点击输出链接或在 Colab 左侧 Files 中手动下载 ZIP。
""")
code('''
archive_name = RUN_NAME + ("_SMOKE_ONLY" if SMOKE_TEST else "") + "_model"
ZIP_PATH = Path(shutil.make_archive(str(WORK_DIR / archive_name), "zip", root_dir=EXPORT_DIR))
print("ZIP:", ZIP_PATH, "size (MiB):", round(ZIP_PATH.stat().st_size / 2**20, 1))
if USE_GOOGLE_DRIVE:
    shutil.copy2(ZIP_PATH, RUN_DIR / ZIP_PATH.name)
    print("Drive 中也已保存:", RUN_DIR / ZIP_PATH.name)
from IPython.display import FileLink
display(FileLink(str(ZIP_PATH)))
from google.colab import files
files.download(str(ZIP_PATH))
''')

md('''
## 12. 下载后如何使用（示例，不会在 notebook 中自动执行）

解压 ZIP，在该文件夹里运行：

```python
import torch
from transformers import AutoProcessor, LayoutLMv3ForTokenClassification
from receipt_layoutlmv3 import predict_ocr_words

processor = AutoProcessor.from_pretrained("model", apply_ocr=False, local_files_only=True)
model = LayoutLMv3ForTokenClassification.from_pretrained("model", local_files_only=True)
model.to("cuda" if torch.cuda.is_available() else "cpu")

# words / boxes 来自你运行 PaddleOCR 的结果；以下仅为格式示例。
# 必须使用 OCR 实际处理的那张图片及其坐标系，尤其注意旋转/去畸变。
words = ["WALMART", "GV WHL MLK 1GAL", "3.48"]
boxes = [[20, 10, 180, 40], [20, 100, 200, 125], [260, 100, 310, 125]]
predictions = predict_ocr_words(model, processor, "receipt.jpg", words, boxes, box_space="pixels")
print(predictions)
```

PaddleOCR 可能输出文字行框；本函数按空白拆词，并让词继承原框。若一个框混合商品名和价格，
位置粒度仍不够精细，这是需要在自采开发集分析的误差来源。
置信度是未校准 softmax 分数，不直接保证“90% 自动接受准确率”。

**下一阶段：**真实 OCR 对齐与少量自采训练数据适配 → 商品/价格配对 → DistilBERT 分类 → 自采测试集端到端评估。
类别与字段不能混淆；`ITEM_PRICE_UNSPECIFIED` 需要结合上下文或人工确认后才能当作整行金额。
金额转换还要处理数据来源的货币与小数格式，本 notebook 不把印尼金额误转为美元 cents。

参考资料：
- [WildReceipt 官方准备说明](https://mmocr.readthedocs.io/en/stable/user_guides/data_prepare/kie.html)
- [WildReceipt 标签定义](https://github.com/open-mmlab/mmocr/blob/main/mmocr/datasets/wildreceipt_dataset.py)
- [CORD 原始说明与字段定义](https://github.com/clovaai/cord)
- [CORD v2 数据](https://huggingface.co/datasets/naver-clova-ix/cord-v2)
- [CORD 已发布的 30 类标签配置（去掉 BIO 前缀）](https://huggingface.co/nielsr/layoutlmv3-finetuned-cord/raw/main/config.json)
- [Hugging Face 图片对象与 bytes/path 存储](https://huggingface.co/docs/datasets/image_load)
- [LayoutLMv3 模型](https://huggingface.co/microsoft/layoutlmv3-base)
- [Transformers 4.57.3 Trainer](https://huggingface.co/docs/transformers/v4.57.3/en/main_classes/trainer)
''')

notebook = nbf.v4.new_notebook(cells=cells)
notebook.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.12"},
    "accelerator": "GPU",
    "colab": {"name": "01_train_layoutlmv3_colab.ipynb", "provenance": [], "gpuType": "T4"},
}
nbf.validate(notebook)
destination = ROOT / "notebooks" / "01_train_layoutlmv3_colab.ipynb"
destination.parent.mkdir(parents=True, exist_ok=True)
nbf.write(notebook, destination)
print(f"Wrote {destination} ({len(cells)} cells)")
