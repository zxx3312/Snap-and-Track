"""Offline checks: synthetic images/tokenizer/tiny random model; no downloads."""
import ast
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import uuid
from types import SimpleNamespace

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


def test_all_published_cord_field_names_are_mapped(tmp_path):
    # Independent catalog from the published CORD model config (BIO removed):
    # https://huggingface.co/nielsr/layoutlmv3-finetuned-cord/raw/main/config.json
    categories = [
        "menu.nm", "menu.num", "menu.unitprice", "menu.cnt", "menu.discountprice",
        "menu.price", "menu.itemsubtotal", "menu.vatyn", "menu.etc", "menu.sub_nm",
        "menu.sub_unitprice", "menu.sub_cnt", "menu.sub_price", "menu.sub_etc",
        "void_menu.nm", "void_menu.price", "sub_total.subtotal_price",
        "sub_total.discount_price", "sub_total.service_price", "sub_total.othersvc_price",
        "sub_total.tax_price", "sub_total.etc", "total.total_price", "total.total_etc",
        "total.cashprice", "total.changeprice", "total.creditcardprice", "total.emoneyprice",
        "total.menutype_cnt", "total.menuqty_cnt",
    ]
    assert len(categories) == 30
    assert set(categories) == set(receipt.CORD_MAP)
    path = tmp_path / "all_fields.png"
    Image.new("RGB", (100, 400), "white").save(path)
    lines = [{"category": category, "words": [{"text": f"word{i}", "quad": {
        "x1": 5, "y1": 10 * i, "x2": 50, "y2": 10 * i,
        "x3": 50, "y3": 10 * i + 8, "x4": 5, "y4": 10 * i + 8,
    }}]} for i, category in enumerate(categories)]
    result = receipt.convert_cord({"valid_line": lines}, path, "all_fields")
    mapped = dict(zip(result["words"], result["labels"]))
    assert len(mapped) == 30
    assert mapped["word16"] == receipt.LABEL2ID["SUBTOTAL"]
    assert mapped["word17"] == receipt.LABEL2ID["RECEIPT_DISCOUNT_UNSPECIFIED"]
    assert mapped["word18"] == receipt.LABEL2ID["SERVICE_CHARGE"]
    assert mapped["word19"] == receipt.LABEL2ID["OTHER_CHARGE"]
    assert mapped["word20"] == receipt.LABEL2ID["TAX"]
    assert mapped["word21"] == -100


@pytest.mark.parametrize("name,canonical", [
    ("subtotal.subtotal_price", "sub_total.subtotal_price"),
    ("sub_total.subtotal_price", "sub_total.subtotal_price"),
    (" SUB_TOTAL.TAX_PRICE ", "sub_total.tax_price"),
    ("menu.sub.nm", "menu.sub_nm"),
])
def test_cord_label_aliases(name, canonical):
    assert receipt.canonical_cord_category(name) == canonical


def test_cord_schema_preflight_checks_all_rows_and_reports_all_unknowns(tmp_path):
    import datasets
    def examples(*categories):
        return datasets.Dataset.from_dict({"ground_truth": [
            json.dumps({"valid_line": [{"category": category, "words": []}]})
            for category in categories
        ], "image": ["this image must not be opened"] * len(categories)})
    corpus = {"train": examples("sub_total.subtotal_price", "subtotal.tax_price"),
              "validation": examples("menu.sub.nm", "sub_total.etc")}
    audit = receipt.audit_cord_schema(corpus, tmp_path / "schema.json")
    assert audit["splits"]["train"]["receipts"] == 2
    assert audit["canonical_category_counts"]["sub_total.subtotal_price"] == 1
    assert audit["canonical_category_counts"]["sub_total.tax_price"] == 1
    assert audit["canonical_category_counts"]["menu.sub_nm"] == 1
    assert audit["unknown_category_counts"] == {}
    assert audit["mapping"]["sub_total.etc"] == {"recognized": True, "target": None}
    corpus["train"] = examples("future.field_a")
    corpus["validation"] = examples("future.field_b")
    with pytest.raises(ValueError) as raised:
        receipt.audit_cord_schema(corpus, tmp_path / "unknown.json")
    assert "future.field_a" in str(raised.value) and "future.field_b" in str(raised.value)
    saved = json.loads((tmp_path / "unknown.json").read_text())
    assert saved["unknown_category_counts"] == {"future.field_a": 1, "future.field_b": 1}


@pytest.mark.parametrize("storage", ["pil", "bytes_dict", "path_dict", "raw_bytes", "path"])
def test_cord_image_storage_decoding(tmp_path, storage):
    image = Image.new("RGBA", (80, 120), (32, 64, 96, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    image_path = tmp_path / "source.png"
    image_path.write_bytes(buffer.getvalue())
    values = {
        "pil": image,
        "bytes_dict": {"bytes": buffer.getvalue(), "path": "producer-machine/missing.png"},
        "path_dict": {"bytes": None, "path": str(image_path)},
        "raw_bytes": buffer.getvalue(), "path": str(image_path),
    }
    decoded = receipt.decode_receipt_image(values[storage])
    assert decoded.size == (80, 120) and decoded.mode == "RGB"
    assert decoded.getpixel((0, 0)) == (32, 64, 96)
    decoded.close()


def test_cord_decoder_preserves_pixel_orientation_and_rejects_empty_storage():
    image = Image.new("RGB", (80, 120), "white")
    exif = Image.Exif()
    exif[274] = 6  # Display orientation would rotate to 120 x 80; do not rotate boxes implicitly.
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    decoded = receipt.decode_receipt_image({"bytes": buffer.getvalue(), "path": None})
    assert decoded.size == (80, 120)
    decoded.close()
    with pytest.raises(ValueError, match="neither usable"):
        receipt.decode_receipt_image({"bytes": None, "path": None})


def test_cord_public_loader_with_real_untyped_parquet(tmp_path, monkeypatch):
    """Reproduce the user's dict return type through real Arrow/HF deserialization."""
    import datasets
    import huggingface_hub
    import pyarrow as pa
    import pyarrow.parquet as pq

    file_lookup = {}
    for split, color in (("train", "white"), ("validation", "gray")):
        buffer = io.BytesIO()
        Image.new("RGB", (80, 120), color).save(buffer, format="PNG")
        truth = {"valid_line": [{"category": "menu.nm", "words": [{"text": "MILK",
            "quad": {"x1": 5, "y1": 10, "x2": 40, "y2": 10,
                     "x3": 40, "y3": 20, "x4": 5, "y4": 20}}]},
            {"category": "sub_total.subtotal_price", "words": [{"text": "12.00",
             "quad": {"x1": 5, "y1": 30, "x2": 40, "y2": 30,
                      "x3": 40, "y3": 40, "x4": 5, "y4": 40}}]}]}
        table = pa.Table.from_pylist([{"image": {"bytes": buffer.getvalue(), "path": "remote/image.png"},
                                      "ground_truth": json.dumps(truth)}])
        path = tmp_path / f"{split}.parquet"
        pq.write_table(table, path)
        file_lookup[f"data/{split}-00000-of-00001.parquet"] = str(path)

    class OfflineHub:
        def dataset_info(self, *args, **kwargs):
            return SimpleNamespace(sha="offline-fixture")

        def list_repo_files(self, *args, **kwargs):
            return list(file_lookup) + ["data/test-00000-of-00001.parquet"]

    downloaded = []

    def local_download(repo, filename, **kwargs):
        assert repo == "naver-clova-ix/cord-v2" and filename in file_lookup
        downloaded.append(filename)
        return file_lookup[filename]

    real_load_dataset = datasets.load_dataset
    loaded_corpora = []
    # HF's Arrow cache filenames exceed Windows MAX_PATH under the long course
    # workspace. This fresh cache contains only the tiny generated fixtures.
    local_cache = Path(tempfile.gettempdir()) / ("sat_" + uuid.uuid4().hex[:8])
    local_cache.mkdir()

    def local_load_dataset(*args, **kwargs):
        kwargs["cache_dir"] = str(local_cache)
        corpus = real_load_dataset(*args, **kwargs)
        assert isinstance(corpus["train"][0]["image"], dict)
        loaded_corpora.append(corpus)
        return corpus

    monkeypatch.setattr(huggingface_hub, "HfApi", OfflineHub)
    monkeypatch.setattr(huggingface_hub, "hf_hub_download", local_download)
    monkeypatch.setattr(datasets, "load_dataset", local_load_dataset)
    train, validation, provenance = receipt.load_public_data(tmp_path / "data", use_wild=False)
    assert len(train) == len(validation) == 1
    assert len(downloaded) == 2 and all("test-" not in filename for filename in downloaded)
    assert train[0]["words"] == ["MILK", "12.00"]
    assert train[0]["labels"] == [receipt.LABEL2ID["ITEM_NAME"], receipt.LABEL2ID["SUBTOTAL"]]
    assert provenance["cord"]["schema_audit"]["unknown_category_counts"] == {}
    assert provenance["cord"]["schema_audit"]["raw_category_counts"]["sub_total.subtotal_price"] == 2
    assert "embedded bytes" in provenance["cord"]["image_decoding"]
    with Image.open(train[0]["image_path"]) as decoded:
        assert decoded.size == (80, 120) and decoded.mode == "RGB"

    # The typed Image feature follows the same path, without EXIF auto-rotation.
    typed = loaded_corpora[0]["train"].cast_column("image", datasets.Image())
    records = receipt.prepare_cord_records(typed, "train", tmp_path / "typed_images")
    assert records[0]["boxes"] == train[0]["boxes"]
    # A partial local PNG is repaired from cached Parquet bytes.
    Path(records[0]["image_path"]).write_bytes(b"interrupted png")
    recovered = receipt.prepare_cord_records(typed, "train", tmp_path / "typed_images")
    with Image.open(recovered[0]["image_path"]) as decoded:
        decoded.verify()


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
    mismatch = receipt.convert_wild(raw, {11: "Prod_item_value", 15: "Prod_price_value", 25: "Others"}, tmp_path)
    assert mismatch["boxes"] == result["boxes"]  # metadata must not rescale real pixel boxes
    assert mismatch["geometry_audit"]["size_mismatch"]
    assert mismatch["geometry_audit"]["declared_size"] == [199, 100]
    assert mismatch["geometry_audit"]["decoded_size"] == [200, 100]


def test_wild_geometry_quarantine_and_small_border_tolerance(tmp_path):
    Image.new("RGB", (100, 100), "white").save(tmp_path / "wild.png")
    raw = {"file_name": "wild.png", "width": 100, "height": 100, "annotations": [
        {"text": "milk", "box": [-1, 10, 99, 10, 99, 20, -1, 20], "label": 11},
    ]}
    result = receipt.convert_wild(raw, {11: "Prod_item_value"}, tmp_path)
    assert result["boxes"][0] == [0, 100, 990, 200]
    assert result["geometry_audit"]["border_clipped_annotations"] == [0]
    raw["annotations"][0]["box"] = [10, 10, 180, 10, 180, 20, 10, 20]
    with pytest.raises(receipt.WildReceiptGeometryError) as raised:
        receipt.convert_wild(raw, {11: "Prod_item_value"}, tmp_path)
    assert raised.value.audit["reason"] == "box_outside_decoded_image"
    assert raised.value.audit["status"] == "quarantined"


def test_public_loader_records_geometry_audit_without_stopping_on_metadata(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    root = data_dir / "wildreceipt"
    root.mkdir(parents=True)
    archive = data_dir / "wildreceipt.tar"
    archive.write_bytes(b"offline fixture; extraction already completed")
    receipt.dump_json(data_dir / "wildreceipt_extraction_complete.json", {})
    (root / "class_list.txt").write_text("11 Prod_item_value\n", encoding="utf-8")
    rows = []
    for i in range(21):
        filename = f"image_{i}.png"
        Image.new("RGB", (100, 100), (i, i, i)).save(root / filename)
        rows.append({"file_name": filename, "width": 99 if i == 0 else 100, "height": 100,
                     "annotations": [{"label": 11, "text": "milk",
                                      "box": [10, 10, 50 if i < 20 else 300, 10,
                                              50 if i < 20 else 300, 20, 10, 20]}]})
    (root / "train.txt").write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    monkeypatch.setattr(receipt, "download_file", lambda *args, **kwargs: archive)
    train, validation, provenance = receipt.load_public_data(data_dir, use_cord=False)
    audit = provenance["wildreceipt"]["geometry_audit"]
    assert len(train) + len(validation) == 20
    assert audit["accepted_size_mismatches"] == 1
    assert audit["quarantined_receipts"] == 1
    assert json.loads((data_dir / "wildreceipt_geometry_audit.json").read_text()) == audit
    assert not any(r["id"].endswith("image_20.png") for r in train + validation)
    # A changed image/coordinate system across many files must still be flagged.
    for row in rows:
        row["annotations"][0]["box"] = [10, 10, 300, 10, 300, 20, 10, 20]
    (root / "train.txt").write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    with pytest.raises(ValueError, match="Too many unsafe"):
        receipt.load_public_data(data_dir, use_cord=False)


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
        assert "files.upload(" not in cell.source  # Only notebook upload; no patch/data upload prompts.
        assert not cell.outputs and cell.execution_count is None
        if cell.source.startswith("%%writefile"):
            assert cell.source.split("\n", 1)[1] == helper
            compile(helper, f"cell_{i}", "exec")
        else:
            compile(transformer.transform_cell(cell.source), f"cell_{i}", "exec")

