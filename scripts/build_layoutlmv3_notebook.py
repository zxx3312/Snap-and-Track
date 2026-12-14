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
# Snap-and-Track: LayoutLMv3 receipt field extraction training v3 (Colab T4)

**Upload only this notebook; the Python files in the repository are not needed.** The data and pretrained weights are downloaded in Colab.

**v3 includes these fixes: WildReceipt size metadata, decoding of CORD image dictionaries, and mapping of the CORD `sub_total.*` labels.**
Before converting images, the categories of all training/validation annotations are checked, and the actual labels and mapping table are saved; all 30 known classes are handled explicitly.
You will not be asked to upload `.py`, data, weight or patch files while it runs. All helper code is embedded in the notebook.

1. In the Colab menu choose **Runtime → Change runtime type → T4 GPU** and use a new runtime.
2. Run from top to bottom. The default is `SMOKE_TEST=False`: training on the full public data for at most 5 epochs, stopping early when validation no longer improves.
3. The last cells generate a ZIP and offer it for download. It contains the model, processor/tokenizer, label description, validation results and inference function.
4. Turning on the optional Google Drive storage is recommended, so that checkpoints are not lost if the connection drops. The ZIP is large; keep the page open while downloading.

The public resources do not need an HF_TOKEN; a yellow notice about a missing token is not an error. Rate limits and authentication errors must be judged separately.

**Training task at this stage**: give OCR text labels such as `ITEM_NAME` and `TOTAL`. These field labels are not the 12 spending categories of DistilBERT.
This is an initial model on public data. It does not include item/price association, currency parsing, DistilBERT or the full application.

**The training input uses the human-made text and position boxes provided with the public data**, `apply_ocr=False`; PaddleOCR is not run again.
The validation metrics here therefore measure **field recognition with given text/boxes**, not "photo → PaddleOCR → final record".
The next step is to align and adapt to real OCR on your self-collected development set, freeze the settings, then evaluate on a separate self-collected test set.
This notebook does not read `testset.pdf` from your repository and does not use the test split of a public benchmark as the final test.

Training time depends on the Colab GPU, the network, receipt length and early stopping, so no exact duration is promised.
""")

md("""
## 1. Install pinned dependencies

Colab's own CUDA/PyTorch is kept and the GPU driver is not reinstalled. Run this only once in a new runtime; if Colab asks for a restart, continue from the next section afterwards.
The Transformers 4.57.3 API is pinned here so that a later release does not break the notebook. No W&B login is required.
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
## 2. Configuration (usually only the Drive switch needs changing)

- `USE_WILDRECEIPT=True` and `USE_CORD=True`: by default, the two public training sources from the proposal are used.
- WildReceipt is split into 90% training / 10% validation from `train.txt` only. CORD uses its official train / validation splits.
- `SMOKE_TEST=True` is only for debugging, limited to 32 training receipts, 8 validation receipts and 10 steps; do not treat it as a real model.
- The T4 defaults are batch size 1, gradient accumulation 16 and FP16. The gradient checkpointing switch is not enabled because this model version does not support it.
- Long receipts use windows of 512 text tokens with an overlap of 128; the end of the receipt is not simply cut off.
- After a disconnect, if you saved to Drive: keep the same `RUN_NAME`, set `RESUME_FROM_CHECKPOINT=True` and run again from the start.
- For a separate experiment, change `RUN_NAME` so that old results are not overwritten or mixed in.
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

assert transformers.__version__ == "4.57.3", "Restart the Colab runtime, then run again from this cell."
assert torch.cuda.is_available(), "First choose T4 GPU as the Colab runtime type."
print("GPU:", torch.cuda.get_device_name(0))
print("VRAM (GiB):", round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1))
print("Python / torch:", platform.python_version(), torch.__version__)
print("Notebook version: v3 — geometry, image decoding, and full CORD label preflight")

USE_GOOGLE_DRIVE = False
USE_WILDRECEIPT = True
USE_CORD = True
SMOKE_TEST = False
RESUME_FROM_CHECKPOINT = False
RUN_NAME = "layoutlmv3_receipts_v3"  # Change the name for a new experiment
SEED = 42
MODEL_NAME = "microsoft/layoutlmv3-base"
MODEL_REVISION = None  # Resolved to an exact commit and saved on the first run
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
    raise RuntimeError("This RUN_NAME already has a checkpoint. To resume, turn on RESUME_FROM_CHECKPOINT; for a new experiment, change RUN_NAME.")
if RESUME_FROM_CHECKPOINT and not last_checkpoint:
    raise RuntimeError("No checkpoint was found; check Drive / RUN_NAME, or turn off the resume switch.")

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
        raise ValueError("The resume configuration differs from the original run; restore the original configuration or use a new RUN_NAME.")
    MODEL_REVISION = previous_config["model_revision"]
    CORD_REVISION = previous_config.get("cord_revision")
set_seed(SEED)
print("Run directory:", RUN_DIR)
''')

md("""
## 3. Write the standalone helper module

This cell contains all the data conversion, window and inference code the notebook needs; no files from an external repository are required.
It is also added to the model ZIP later, which makes it easy to load the trained model in the project.
""")
helper_source = (ROOT / "src" / "receipt_layoutlmv3.py").read_text(encoding="utf-8")
cells.append(nbf.v4.new_code_cell("%%writefile /content/receipt_layoutlmv3.py\n" + helper_source))
code('''
if "/content" not in sys.path:
    sys.path.insert(0, "/content")
import importlib
import receipt_layoutlmv3
importlib.reload(receipt_layoutlmv3)  # When section 3 is rerun, use the version just written instead of the import cache
from receipt_layoutlmv3 import (
    LABELS, LABEL2ID, ID2LABEL, WILD_MAP, CORD_MAP, CORD_ALIASES,
    load_public_data, unique_receipts, ReceiptWindows,
    tagging_metrics, merge_window_predictions, predict_ocr_words,
    dump_json, file_sha256, decode_receipt_image,
)
print("Number of field classes (including O):", len(LABELS))
display(pd.DataFrame({"label_id": range(len(LABELS)), "field_label": LABELS}))

# Before downloading real data, check that CORD's {bytes, path} image storage can be decoded.
from io import BytesIO
from PIL import Image
buffer = BytesIO()
Image.new("RGB", (16, 24), "white").save(buffer, format="PNG")
decoded = decode_receipt_image({"bytes": buffer.getvalue(), "path": "not_a_local_file.png"})
assert decoded.size == (16, 24) and decoded.mode == "RGB"
decoded.close()
print("CORD Parquet image dictionary decoding self-check passed.")
''')

md("""
## 4. Download, convert and deduplicate in the cloud

**Label meaning:**

| Original annotation | Training label | Note |
|---|---|---|
| WildReceipt `Prod_price_value` | `ITEM_PRICE_UNSPECIFIED` | The original data does not say whether it is a unit price or a line amount, so it must not be passed off as a line amount |
| CORD `menu.unitprice` / `menu.price` | `UNIT_PRICE` / `LINE_AMOUNT` | Keeps the difference in price meaning |
| CORD `menu.itemsubtotal` | `ITEM_NET_AMOUNT` | The amount after discount is separate from the original line amount |
| CORD discount fields | `*_DISCOUNT_UNSPECIFIED` | Keeps the original information; no assumption is made here about the sign or meaning of the discount amount |
| CORD submenu fields | `SUBITEM_*` | Keeps sub-items so that they are not mixed in as repeated main items |
| Unknown / Ignore / ambiguous Others | `-100` | Not part of the loss or metrics, and must not be treated as O by mistake |

The public version of CORD has no complete store/date annotations, and no store or date labels are made up for it.
CORD contains Indonesian receipts, so there is a domain gap to the target US English receipts. When a multi-word WildReceipt box is split into words, the original box is reused.
This approximates with region boxes; the code does not fake exact word boxes. Position sorting uses only the boxes, not the human-made item/group information.

Downloading may take several minutes and several GB of cloud disk. The WildReceipt archive includes test.txt, but the code never reads it.
Exact duplicate images are removed, keeping the validation copy first; this does not guarantee that near-duplicate photos are removed.

The size metadata of WildReceipt may differ from the actual image. The code normalizes the original pixel boxes by the size of the decoded image,
records the difference, does not stop just because the sizes differ, and does not guess a rotation or scale. Only very small border clipping is allowed;
boxes that are clearly out of range or invalid put that public training sample on an audit quarantine list. If more than 5% are quarantined, the run pauses and asks for the data to be checked first.
The audit is saved to `data/wildreceipt_geometry_audit.json` and exported with the reports.

CORD's Parquet images may be PIL objects or `{"bytes": ..., "path": ...}` dictionaries.
The embedded image bytes are decoded explicitly here, which supports both return types and keeps the original pixel orientation that matches the annotations.
Downloaded Parquet files and the complete image cache are reused within the same runtime.

The actual labels use names such as `sub_total.subtotal_price`; the mapping also accepts the `subtotal.*` spelling from the documentation.
`menu.sub_nm` and the nested `menu.sub.nm` are normalized to the same sub-item field. Before decoding images, all
train / validation text annotations are scanned and `cord_schema_audit.json` is saved, so every label is checked at once.
Unknown classes are never guessed to be O; if the data source adds classes later, this check lists all missing mappings at once.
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
    assert previous_manifest == manifest, "The data split changed since the original run; use a new RUN_NAME."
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
print("Fields without positive examples in this training run:", [name for i, name in ID2LABEL.items() if i and not train_counts[i]])
print("Exact duplicates removed:", len(duplicate_audit))
''')

md("""
## 5. Look at the training annotations and check boxes and labels

First check the overlay images and the text table below. Colors only separate the fields and do not show predictions.
This step is for finding coordinate or mapping errors; fix any problem before training.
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
## 6. Load the pretrained model and build windows for long receipts

The download is the pretrained base model; the notice that the new field classification head is randomly initialized is normal.
Windows are merged by global word ID, and each word counts in the loss and score only in the window that gives it the most context.
Repeated purchases keep different IDs and are not deduplicated by text. When a word is cut at a window border, its second half is not mislabeled as a new word.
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
print("Training / validation windows:", len(train_dataset), len(val_dataset))
print("Unsupervised windows dropped from training:", train_dataset.dropped_unlabeled_windows)
assert sum(sum(y != -100 for y in w["labels"]) for w in val_dataset.windows) == sum(
    sum(y != -100 for y in r["labels"]) for r in val_records
), "Validation words must not be scored twice because of overlapping windows"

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

# Run one forward/backward check first, without updating the weights.
batch = {k: v.to("cuda") for k, v in default_data_collator([train_dataset[0]]).items()}
model.train()
with torch.autocast(device_type="cuda", dtype=torch.float16):
    check_loss = model(**batch).loss
assert torch.isfinite(check_loss), "Non-finite loss; check the training labels and inputs first"
check_loss.backward()
print("Forward/backward pass OK, initial loss:", float(check_loss.detach()))
model.zero_grad(set_to_none=True)
del batch, check_loss
gc.collect()
torch.cuda.empty_cache()
set_seed(SEED)
''')

md("""
## 7. Train and choose the best checkpoint on the public validation set

The selection metric is **field micro-F1 (without the O label, ignoring -100)**. This is a word-level field classification metric,
**not the item F1 in the proposal, which matches "item name + exact amount"**. It is used first during public training;
later adaptation on the self-collected development set should add item decoding and model selection by item F1.

FP16 + batch 1 fits the memory budget of a T4. If it still runs out of memory, restart first to release the old model; then set `MAX_LENGTH=384, STRIDE=96`
and use a new RUN_NAME to rebuild the windows. Raising gradient accumulation alone does not fix an out-of-memory error on a single batch.
""")
code('''
def compute_metrics(evaluation):
    return tagging_metrics(evaluation.predictions, evaluation.label_ids)

def compact_logits(logits, labels):
    if isinstance(logits, tuple):
        logits = logits[0]
    return logits.argmax(dim=-1)  # Do not accumulate all floating-point logits on the CPU

class ReceiptTrainer(Trainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        # Keep windows with only unknown labels during validation for complete inference, and prevent NaN from the CE when everything is -100.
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
## 8. Validation results, analysis by source and window merging

Each original word is scored once. The report includes the support, precision/recall/F1 of each field, the confusion matrix, and separate statistics for WildReceipt/CORD.
`field_macro_f1_fixed_schema` includes all non-O fields, and fields without positive examples count as 0; look at the support as well.
This is not the 12-category spending classification and not the final test of the whole project. Do not use these numbers in place of the self-collected evaluation.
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
## 9. Look at actual predictions on a public validation receipt

The text/boxes below come from the dataset, not from live OCR; they are for checking field predictions. Only the first 80 words are shown here.
The full predictions are saved in the report JSON, and the end of long receipts is not removed because of the display limit.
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
## 10. Export the best model, processor and reusable inference function

`model/` in the ZIP can be loaded directly with `from_pretrained(local directory)` and contains the safetensors, config, vocabulary and preprocessing configuration.
`receipt_layoutlmv3.py` provides `predict_ocr_words`, which takes an image and OCR text/boxes in the same coordinate system.
The output is words with fields, boxes and confidence; item and amount pairing and DistilBERT classification are implemented in the next stage.
""")
code('''
MODEL_DIR = EXPORT_DIR / "model"
MODEL_DIR.mkdir(parents=True, exist_ok=True)
trainer.save_model(str(MODEL_DIR))  # load_best_model_at_end=True, so this is the best model on the validation set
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

# Check that the exported model can be reloaded offline, without starting a new model download.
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
print("Offline reload check passed:", MODEL_DIR)
''')

md("""
## 11. Download the ZIP

Keep the original ZIP after the model is downloaded. If Drive is not turned on, files under `/content` may be lost when Colab disconnects.
If the browser does not start the download automatically, click the output link or download the ZIP by hand from Files on the left side of Colab.
""")
code('''
archive_name = RUN_NAME + ("_SMOKE_ONLY" if SMOKE_TEST else "") + "_model"
ZIP_PATH = Path(shutil.make_archive(str(WORK_DIR / archive_name), "zip", root_dir=EXPORT_DIR))
print("ZIP:", ZIP_PATH, "size (MiB):", round(ZIP_PATH.stat().st_size / 2**20, 1))
if USE_GOOGLE_DRIVE:
    shutil.copy2(ZIP_PATH, RUN_DIR / ZIP_PATH.name)
    print("Also saved to Drive:", RUN_DIR / ZIP_PATH.name)
from IPython.display import FileLink
display(FileLink(str(ZIP_PATH)))
from google.colab import files
files.download(str(ZIP_PATH))
''')

md('''
## 12. How to use it after downloading (example, not run automatically in the notebook)

Unzip the ZIP and run in that folder:

```python
import torch
from transformers import AutoProcessor, LayoutLMv3ForTokenClassification
from receipt_layoutlmv3 import predict_ocr_words

processor = AutoProcessor.from_pretrained("model", apply_ocr=False, local_files_only=True)
model = LayoutLMv3ForTokenClassification.from_pretrained("model", local_files_only=True)
model.to("cuda" if torch.cuda.is_available() else "cpu")

# words / boxes come from your own PaddleOCR run; the following only shows the format.
# You must use the exact image that OCR processed and its coordinate system; watch out for rotation/unwarping in particular.
words = ["WALMART", "GV WHL MLK 1GAL", "3.48"]
boxes = [[20, 10, 180, 40], [20, 100, 200, 125], [260, 100, 310, 125]]
predictions = predict_ocr_words(model, processor, "receipt.jpg", words, boxes, box_space="pixels")
print(predictions)
```

PaddleOCR may output boxes for whole text lines; this function splits words at spaces and each word inherits the original box. If one box mixes an item name and a price,
the position detail is still not fine enough; this is a source of error to analyze on the self-collected development set.
The confidence is an uncalibrated softmax score and does not directly guarantee "90% accuracy for automatic acceptance".

**Next stage:** align real OCR and adapt with a small amount of self-collected training data → item/price pairing → DistilBERT classification → end-to-end evaluation on the self-collected test set.
Categories and fields must not be confused; `ITEM_PRICE_UNSPECIFIED` can be treated as a line amount only after considering the context or a manual confirmation.
Amount conversion must also handle the currency and decimal format of the data source; this notebook does not convert Indonesian amounts to US cents by mistake.

References:
- [Official WildReceipt preparation guide](https://mmocr.readthedocs.io/en/stable/user_guides/data_prepare/kie.html)
- [WildReceipt label definitions](https://github.com/open-mmlab/mmocr/blob/main/mmocr/datasets/wildreceipt_dataset.py)
- [Original CORD description and field definitions](https://github.com/clovaai/cord)
- [CORD v2 data](https://huggingface.co/datasets/naver-clova-ix/cord-v2)
- [Published 30-class CORD label configuration (without the BIO prefixes)](https://huggingface.co/nielsr/layoutlmv3-finetuned-cord/raw/main/config.json)
- [Hugging Face image objects and bytes/path storage](https://huggingface.co/docs/datasets/image_load)
- [LayoutLMv3 model](https://huggingface.co/microsoft/layoutlmv3-base)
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
