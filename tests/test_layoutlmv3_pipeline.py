"""Offline checks: synthetic images/tokenizer/tiny random model; no downloads."""
import ast
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import uuid

os.environ["USE_TF"] = "0"
os.environ["USE_FLAX"] = "0"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import nbformat
import numpy as np
from PIL import Image
import pytest
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import receipt_layoutlmv3 as receipt


@pytest.fixture
def tmp_path():
    # Managed Windows sessions may deny pytest's pre-existing global temp root.
    # Use a new directory in this repository; no recursive cleanup is performed.
    path = ROOT / ".test_runs" / uuid.uuid4().hex
    path.mkdir(parents=True)
    return path


@pytest.fixture
def processor(tmp_path):
    from tokenizers import ByteLevelBPETokenizer
    from transformers import LayoutLMv3TokenizerFast, LayoutLMv3ImageProcessor, LayoutLMv3Processor
    bpe = ByteLevelBPETokenizer()
    bpe.train_from_iterator(
        ["STORE milk tea 3.48 total 10.44 repeated purchased goods quantity"],
        vocab_size=280, min_frequency=1,
        special_tokens=["<s>", "<pad>", "</s>", "<unk>", "<mask>"],
    )
    bpe.save_model(str(tmp_path))
    tokenizer = LayoutLMv3TokenizerFast(vocab_file=str(tmp_path / "vocab.json"),
                                      merges_file=str(tmp_path / "merges.txt"), add_prefix_space=True)
    image_processor = LayoutLMv3ImageProcessor(apply_ocr=False, size={"height": 32, "width": 32})
    return LayoutLMv3Processor(image_processor, tokenizer)


def record(tmp_path, words=None):
    path = tmp_path / "receipt.png"
    Image.new("RGB", (80, 120), "white").save(path)
    words = words or ["STORE", "milk", "3.48", "milk", "3.48", "TOTAL", "6.96"]
    return {"id": "synthetic:1", "source": "synthetic", "image_path": str(path),
            "words": words, "boxes": [[20, min(20 * i, 900), 500, min(20 * i + 15, 950)]
                                       for i in range(len(words))],
            "labels": [receipt.LABEL2ID["ITEM_NAME"]] * len(words),
            "region_ids": [str(i) for i in range(len(words))]}


def test_label_semantics_and_ignored_regions(tmp_path):
    assert receipt.WILD_MAP["Prod_price_value"] == "ITEM_PRICE_UNSPECIFIED"
    assert receipt.CORD_MAP["menu.unitprice"] == "UNIT_PRICE"
    assert receipt.CORD_MAP["menu.price"] == "LINE_AMOUNT"
    assert receipt.CORD_MAP["menu.itemsubtotal"] == "ITEM_NET_AMOUNT"
    image = tmp_path / "cord.png"
    Image.new("RGB", (100, 100), "white").save(image)
    quad = {"x1": 10, "y1": 10, "x2": 40, "y2": 10, "x3": 40, "y3": 20, "x4": 10, "y4": 20}
    gt = {"valid_line": [
        {"category": "menu.price", "words": [{"text": "12.00", "quad": quad, "is_key": False}]},
        {"category": "menu.etc", "words": [{"text": "unknown", "quad": quad}]},
        {"category": "total.total_price", "words": [{"text": "TOTAL", "quad": quad, "is_key": True}]},
    ]}
    converted = receipt.convert_cord(gt, image, "cord:test")
    mapping = dict(zip(converted["words"], converted["labels"]))
    assert mapping == {"12.00": receipt.LABEL2ID["LINE_AMOUNT"], "unknown": -100, "TOTAL": 0}
    gt["valid_line"][0]["category"] = "new.unreviewed.label"
    with pytest.raises(ValueError, match="Unmapped"):
        receipt.convert_cord(gt, image, "cord:test")


def test_wild_conversion_uses_real_image_dimensions(tmp_path):
    image = tmp_path / "wild.png"
    Image.new("RGB", (200, 100), "white").save(image)
    raw = {"file_name": "wild.png", "width": 200, "height": 100, "annotations": [
        {"text": "MILK WHOLE", "box": [10, 10, 100, 10, 100, 20, 10, 20], "label": 11},
        {"text": "3.48", "box": [120, 10, 180, 10, 180, 20, 120, 20], "label": 15},
        {"text": "???", "box": [10, 50, 20, 50, 20, 60, 10, 60], "label": 25},
    ]}
    result = receipt.convert_wild(raw, {11: "Prod_item_value", 15: "Prod_price_value", 25: "Others"}, tmp_path)
    assert result["words"][:3] == ["MILK", "WHOLE", "3.48"]
    assert result["boxes"][0] == result["boxes"][1] == [50, 100, 500, 200]
    assert result["labels"][-1] == -100
    raw["width"] = 199
    with pytest.raises(ValueError, match="size mismatch"):
        receipt.convert_wild(raw, {11: "Prod_item_value"}, tmp_path)


def test_boxes_and_tar_traversal(tmp_path):
    assert receipt.normalize_box([110, 80, -10, -20], 100, 100) == [0, 0, 1000, 800]
    with pytest.raises(ValueError):
        receipt.normalize_box([np.nan, 0, 1, 1], 100, 100)
    archive = tmp_path / "malicious.tar"
    with tarfile.open(archive, "w") as tar:
        info = tarfile.TarInfo("../escaped.txt")
        info.size = 4
        tar.addfile(info, io.BytesIO(b"oops"))
    with pytest.raises(ValueError, match="Unsafe"):
        receipt.safe_extract_tar(archive, tmp_path / "safe")
    assert not (tmp_path / "escaped.txt").exists()


def test_exact_duplicate_receipts_do_not_cross_splits(tmp_path):
    first = record(tmp_path)
    duplicate = dict(first, id="copy:2")
    train, val, removed = receipt.unique_receipts([first], [duplicate])
    assert not train and len(val) == 1 and len(removed) == 1


def test_long_receipt_window_ownership_and_merge(processor, tmp_path):
    example = record(tmp_path, ["milk"] * 50 + ["x" * 90] + ["3.48"] * 50)
    example["labels"][3] = -100
    dataset = receipt.ReceiptWindows([example], processor, max_length=32, stride=8)
    assert len(dataset) > 1
    owned = [wid for w in dataset.windows for wid in w["owned_word_ids"] if wid >= 0]
    assert sorted(owned) == list(range(len(example["words"])))
    assert sum(y != -100 for w in dataset.windows for y in w["labels"]) == len(example["words"]) - 1
    predictions = np.zeros((len(dataset), 32), dtype=int)
    for i, window in enumerate(dataset.windows):
        for position, word_id in enumerate(window["owned_word_ids"]):
            if word_id >= 0:
                predictions[i, position] = word_id % len(receipt.LABELS)
    assert receipt.merge_window_predictions(dataset, predictions)[0] == [
        i % len(receipt.LABELS) for i in range(len(example["words"]))]
    tensor_sample = dataset[0]
    assert tensor_sample["pixel_values"].shape == (3, 32, 32)
    assert tensor_sample["bbox"].shape == (32, 4)


def test_metrics_count_false_positives_on_o_and_ignore_unknown():
    # One true field, one false positive on O; ignored word must not affect score.
    result = receipt.tagging_metrics([1, 1, 2], [1, 0, -100])
    assert result["field_micro_precision"] == 0.5
    assert result["field_micro_recall"] == 1.0
    assert result["field_micro_f1"] == pytest.approx(2 / 3)
    assert result["supervised_words"] == 2


def notebook_functions():
    notebook = nbformat.read(ROOT / "notebooks" / "01_train_layoutlmv3_colab.ipynb", as_version=4)
    from transformers import Trainer
    namespace = {"Trainer": Trainer, "tagging_metrics": receipt.tagging_metrics}
    for cell in notebook.cells:
        if cell.cell_type == "code" and "class ReceiptTrainer" in cell.source:
            tree = ast.parse(cell.source)
            definitions = ast.Module(body=[node for node in tree.body
                                          if isinstance(node, (ast.FunctionDef, ast.ClassDef))], type_ignores=[])
            exec(compile(definitions, "notebook_trainer", "exec"), namespace)
    return namespace


def test_tiny_model_train_save_reload_and_inference(processor, tmp_path):
    from transformers import LayoutLMv3Config, LayoutLMv3ForTokenClassification
    from transformers import TrainingArguments, default_data_collator, AutoProcessor
    torch.set_num_threads(2)
    example = record(tmp_path)
    unknown = dict(example, id="unknown", labels=[-100] * len(example["words"]))
    train = receipt.ReceiptWindows([example], processor, max_length=32, stride=8, training=True)
    validation = receipt.ReceiptWindows([example, unknown], processor, max_length=32, stride=8)
    cfg = LayoutLMv3Config(
        vocab_size=len(processor.tokenizer), hidden_size=24, num_hidden_layers=1,
        num_attention_heads=4, intermediate_size=48, coordinate_size=4, shape_size=4,
        input_size=32, patch_size=16, max_position_embeddings=514,
        num_labels=len(receipt.LABELS), id2label=receipt.ID2LABEL, label2id=receipt.LABEL2ID,
    )
    model = LayoutLMv3ForTokenClassification(cfg)
    original = next(model.classifier.parameters()).detach().clone()
    functions = notebook_functions()
    trainer = functions["ReceiptTrainer"](
        model=model,
        args=TrainingArguments(
            output_dir=str(tmp_path / "checkpoints"), max_steps=2,
            per_device_train_batch_size=1, per_device_eval_batch_size=1,
            gradient_accumulation_steps=2, learning_rate=1e-3,
            eval_strategy="steps", eval_steps=1, save_strategy="steps", save_steps=1,
            save_total_limit=1, load_best_model_at_end=True,
            metric_for_best_model="field_micro_f1", greater_is_better=True,
            gradient_checkpointing=False,
            report_to="none", use_cpu=True, disable_tqdm=True, dataloader_pin_memory=False,
        ),
        train_dataset=train, eval_dataset=validation, data_collator=default_data_collator,
        processing_class=processor, compute_metrics=functions["compute_metrics"],
        preprocess_logits_for_metrics=functions["compact_logits"],
    )
    trainer.train()
    assert not torch.equal(original, next(model.classifier.parameters()))
    prediction = trainer.predict(validation)
    assert np.isfinite(prediction.metrics["test_loss"])
    assert prediction.metrics["test_supervised_words"] == len(example["words"])
    assert len(receipt.merge_window_predictions(validation, prediction.predictions)) == 2
    saved = tmp_path / "saved_model"
    trainer.save_model(str(saved))
    processor.save_pretrained(saved)
    loaded = LayoutLMv3ForTokenClassification.from_pretrained(saved, local_files_only=True)
    loaded_processor = AutoProcessor.from_pretrained(saved, apply_ocr=False, local_files_only=True)
    assert loaded.config.id2label == receipt.ID2LABEL
    for key, value in model.state_dict().items():
        assert torch.equal(value, loaded.state_dict()[key])
    output = receipt.predict_ocr_words(loaded, loaded_processor, example["image_path"],
                                      example["words"], example["boxes"], box_space="normalized",
                                      max_length=32, stride=8)
    assert len(output) == len(example["words"])
    assert [row["ocr_region_id"] for row in output] == list(range(len(example["words"])))
    assert all(0 <= row["confidence"] <= 1 for row in output)


def test_standalone_notebook_schema_and_code_cells():
    from IPython.core.inputtransformer2 import TransformerManager
    notebook = nbformat.read(ROOT / "notebooks" / "01_train_layoutlmv3_colab.ipynb", as_version=4)
    nbformat.validate(notebook)
    transformer = TransformerManager()
    helper = (ROOT / "src" / "receipt_layoutlmv3.py").read_text(encoding="utf-8")
    for i, cell in enumerate(notebook.cells):
        if cell.cell_type != "code":
            continue
        assert not cell.outputs and cell.execution_count is None
        if cell.source.startswith("%%writefile"):
            assert cell.source.split("\n", 1)[1] == helper
            compile(helper, f"cell_{i}", "exec")
        else:
            compile(transformer.transform_cell(cell.source), f"cell_{i}", "exec")

